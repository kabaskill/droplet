"""Bounded city badges using the same nearby-station ranking as city details."""
import json
from datetime import UTC, datetime

from redis.exceptions import RedisError
from sqlalchemy import text

from backend.cache.environment import client
from backend.repositories.environment import cache_generation
from backend.platform.assessments import read_assessment
from backend.platform.discovery import readings_for_stations
from backend.repositories.discovery import evaluate_stations, rank_stations, snapshot_expiry
from backend.services.environment_contracts import digest

METRICS = {'water': ('water_level', 'instant'), 'discharge': ('discharge', 'instant'),
           'rainfall': ('precipitation', 'rolling_24h'), 'temperature': ('temperature', 'hourly')}


def classification(topic, reading, assessment=None):
    if not reading:
        return 'missing'
    if reading.get('status') != 'current':
        return 'stale'
    if topic == 'air':
        value = reading['value']
        return 'good' if value in (0, 1) else 'moderate' if value == 2 else 'poor' if value in (3, 4) else 'unknown'
    if topic == 'water' and reading.get('condition') in ('low', 'normal', 'high'):
        return reading['condition']
    if assessment and assessment['availability'] == 'current' and assessment.get('seasonal'):
        return {'below': 'low', 'above': 'high', 'typical': 'normal'}[assessment['seasonal']['classification']]
    return 'unknown'


def add_summaries(session, places, topic):
    if topic == 'all' or not places:
        return
    now = datetime.now(UTC)
    # Only the highest-ranked visible places receive badges. No country-wide assessment pass.
    candidates = places[:24]
    cache = client()
    pending = []
    for place in candidates:
        key = 'droplet:map-summary:3:' + digest([place['id'], place['releaseId'], topic])
        version = cache_generation(session, ['city', 'badge-v3', place['id']])
        try:
            raw = cache.get(key)
            if raw:
                saved = json.loads(raw)
                if saved.get('generation') == version and now < datetime.fromisoformat(saved['expiresAt']):
                    place['summary'] = saved['summary']
                    continue
        except (RedisError, ValueError, TypeError, KeyError):
            pass
        pending.append((place, key, version))
    if not pending:
        return
    records = session.execute(text('''
        SELECT p.id AS place_id,s.*,ST_Distance(s.geom::geography,p.geom::geography)/1000 AS "distanceKm",
            CASE WHEN a.geom IS NULL THEN NULL ELSE ST_Covers(a.geom,s.geom) END AS "inArea",
            ST_X(s.geom) AS longitude,ST_Y(s.geom) AS latitude
        FROM discovery_locations p LEFT JOIN discovery_areas a ON a.id=p.ags
        CROSS JOIN LATERAL (
            SELECT * FROM discovery_stations s WHERE s.active
                AND ST_DWithin(s.geom::geography,p.geom::geography,150000)
            ORDER BY s.geom::geography <-> p.geom::geography,s.id LIMIT 2500
        ) s
        WHERE p.id=ANY(CAST(:ids AS text[])) AND s.products @> CAST(:products AS jsonb)
    '''), {'ids': [place['id'] for place, _, _ in pending], 'products': json.dumps([topic])}).mappings().all()
    readings = readings_for_stations(session, list({row['id'] for row in records}))
    by_place = {}
    for row in records:
        by_place.setdefault(row['place_id'], []).append(dict(row, readings=readings.get(row['id'], {})))
    assessments = {}
    for place, key, version in pending:
        stations = evaluate_stations(by_place.get(place['id'], []), now)
        ranked = rank_stations(stations, topic)['stations']
        primary = next((station for station in ranked if topic in station['readings']), None)
        reading = primary['readings'][topic] if primary else None
        assessment = None
        if primary and topic in METRICS and reading.get('status') == 'current':
            identity = primary['id'], topic
            if identity not in assessments:
                metric, resolution = METRICS[topic]
                assessments[identity] = read_assessment(session, primary['id'], metric, resolution, now)
            assessment = assessments[identity]
        summary = {'kind': classification(topic, reading, assessment), 'topic': topic,
                   'stationId': primary['id'] if primary else None,
                   'stationName': primary['name'] if primary else None,
                   'observedAt': reading['observedAt'] if reading else None}
        if assessment and assessment['availability'] != 'current':
            summary['kind'] = 'missing' if assessment['availability'] == 'withdrawn' else 'stale'
        place['summary'] = summary
        expiry = snapshot_expiry(stations, now)
        if version != cache_generation(session, ['city', 'badge-v3', place['id']]):
            continue
        try:
            cache.setex(key, max(1, min(60, int((expiry-now).total_seconds()))),
                        json.dumps({'summary': summary, 'expiresAt': expiry.isoformat(), 'generation': version}))
        except RedisError:
            pass
