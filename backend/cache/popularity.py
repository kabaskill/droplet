"""Bounded warm set: recent municipality demand, then population-ranked seeds."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from redis.exceptions import RedisError
from sqlalchemy import text

from backend.cache.cities import city_snapshot
from backend.cache.environment import client
from backend.repositories.discovery import location
from backend.services.environment_contracts import digest

# Deutscher Staedtetag, population rank at 31 December 2025 (census 2022 basis):
# https://www.staedtetag.de/files/dst/docs/Wir-ueber-uns/Statistik-der-Staedte/2026/1-abc-311225.pdf
# GN250 settlement population is not municipality population; do not rank by it.
SEEDS = (
    ("11000000", "Berlin"), ("02000000", "Hamburg"), ("09162000", "München"),
    ("05315000", "Köln"), ("06412000", "Frankfurt am Main"), ("05111000", "Düsseldorf"),
    ("14713000", "Leipzig"), ("08111000", "Stuttgart"), ("05913000", "Dortmund"),
    ("05113000", "Essen"), ("04011000", "Bremen"), ("14612000", "Dresden"),
    ("03241001", "Hannover"), ("09564000", "Nürnberg"), ("05112000", "Duisburg"),
    ("05911000", "Bochum"), ("05124000", "Wuppertal"), ("05711000", "Bielefeld"),
    ("05314000", "Bonn"), ("08222000", "Mannheim"),
)
WARM_LIMIT = 20
MIN_VISITS = 3

# A session contributes at most one visit per municipality per UTC day and at
# most 100 municipalities/day. All operations are atomic. Keys expire naturally.
VISIT = """
if redis.call('EXISTS',KEYS[1]) == 1 then return 0 end
local n = tonumber(redis.call('GET',KEYS[2]) or '0')
if n >= 100 then return 0 end
redis.call('SET',KEYS[1],'1','EX',ARGV[1])
redis.call('INCR',KEYS[2])
redis.call('EXPIRE',KEYS[2],ARGV[1])
return 1
"""


def record_visit(session, place_id, session_id, *, redis=None, now=None):
    """Approximate demand, never page refreshes, polls, or warmer reads."""
    UUID(session_id)  # Reject unbounded or malformed analytics identifiers.
    place = location(session, place_id)
    if not place or not place["ags"]:
        return False
    now = now or datetime.now(UTC)
    day = now.date()
    # Scope deduplication to the database too (production and dev can share Redis).
    namespace = session.scalar(text("SELECT namespace FROM environment_versions WHERE id='views'"))
    prefix = "droplet:visits:" + digest([namespace, day.isoformat(), session_id])
    try:
        cache = redis if redis is not None else client()
        accepted = cache.eval(VISIT, 2, prefix + ":" + place["ags"], prefix + ":count", 90000)
    except RedisError:
        return False  # Analytics must never make city selection fail.
    if not accepted:
        return False
    session.execute(text("""
        INSERT INTO city_visit_days(day,ags,visits) VALUES(:day,:ags,1)
        ON CONFLICT(day,ags) DO UPDATE SET visits=city_visit_days.visits+1
    """), {"day": day, "ags": place["ags"]})
    return True


def choose_warm_ags(visits):
    """Three counted sessions in seven UTC dates qualifies a city to displace a seed."""
    demanded = sorted(((ags, count) for ags, count in visits.items() if count >= MIN_VISITS),
                      key=lambda pair: (-pair[1], pair[0]))
    return list(dict.fromkeys([ags for ags, _ in demanded] + [ags for ags, _ in SEEDS]))[:WARM_LIMIT]


def warm_places(session, *, now=None):
    now = now or datetime.now(UTC)
    rows = session.execute(text("""
        SELECT v.ags,sum(v.visits)::bigint FROM city_visit_days v
        WHERE v.day BETWEEN :start AND :end AND EXISTS (
            SELECT FROM discovery_locations p WHERE p.active AND p.ags=v.ags)
        GROUP BY v.ags
    """), {"start": now.date() - timedelta(days=6), "end": now.date()})
    visits = dict(rows.all())
    selected = choose_warm_ags(visits)
    names = dict(SEEDS)
    places, missing = [], []
    for ags in selected:
        # Prefer the named municipality over a GN250 district sharing its AGS.
        id = session.scalar(text("""
            SELECT id FROM discovery_locations WHERE active AND ags=:ags
            ORDER BY (name=:name) DESC,(name=municipality) DESC,population DESC,id LIMIT 1
        """), {"ags": ags, "name": names.get(ags, "")})
        if id:
            place = location(session, id)
            places.append(dict(place, visits=int(visits.get(ags, 0)),
                               municipalityName=names.get(ags) or place["municipality"] or place["name"]))
        else:
            missing.append(ags)
    return places, missing


def warm_cache(session_scope):
    cache = client()
    try:
        cache.ping()
    except RedisError:
        return {"status": "unavailable", "cities": []}
    with session_scope() as session:
        session.execute(text("DELETE FROM city_visit_days WHERE day < CURRENT_DATE - 30"))
        places, missing = warm_places(session)
    results = []
    for place in places:
        # End each transaction so later cities see newly committed source data.
        with session_scope() as session:
            _, metadata = city_snapshot(session, place, redis=cache, refresh_ahead=timedelta(minutes=3))
        results.append(dict(id=place["id"], name=place["municipalityName"], placeName=place["name"], visits=place["visits"], cache=metadata["status"]))
    return dict(status="ok", cities=results, missing=missing)
