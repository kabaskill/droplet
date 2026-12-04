"""Canonical city snapshots shared by all topic views and the scheduled warmer."""
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from backend.cache.environment import cached_view
from backend.repositories.discovery import evaluate_stations, rank_stations, station_rows, snapshot_expiry

TOPICS = ("water", "discharge", "rainfall", "temperature", "air")


def city_snapshot(session, place, *, refresh_ahead=timedelta(0), redis=None):
    now = datetime.now(UTC)

    def build():
        stations = evaluate_stations(station_rows(session, place["id"]), now)
        by_id, rankings, summaries = {}, {}, {}
        for topic in TOPICS:
            ranked = rank_stations(stations, topic)
            candidates = ranked.pop("stations")
            ids = [row["id"] for row in candidates]
            by_id.update((row["id"], row) for row in candidates)
            rankings[topic] = dict(ranked, stationIds=ids)
            summaries[topic] = dict(radiusKm=ranked["radiusKm"], stationIds=ids,
                                    primaryId=next((row["id"] for row in candidates if topic in row["readings"]), None))
        area = session.scalar(text("""
            SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom,0.0002))
            FROM discovery_areas WHERE id=:ags
        """), {"ags": place["ags"]})
        return dict(stations=list(by_id.values()), topics=summaries, rankings=rankings,
                    boundary=json.loads(area) if area else None,
                    validUntil=snapshot_expiry(stations, now).isoformat())

    return cached_view(session, ["city", "bundle-v2", place["id"], place["releaseId"]], build,
                       now=now, redis=redis, refresh_ahead=refresh_ahead,
                       expires_at=lambda value: datetime.fromisoformat(value["validUntil"]))


def project_snapshot(snapshot, topic, now):
    stations = evaluate_stations(snapshot["stations"], now)
    if topic == "all":
        return dict(stations=stations, topics=snapshot["topics"], representative=False)
    ranking = snapshot["rankings"][topic]
    by_id = {row["id"]: row for row in stations}
    return {**{key: value for key, value in ranking.items() if key != "stationIds"},
            "stations": [by_id[id] for id in ranking["stationIds"]]}
