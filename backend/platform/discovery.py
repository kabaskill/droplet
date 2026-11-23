"""Project the normalized store into the established city and map response."""

from collections import defaultdict

from sqlalchemy import text

from backend.platform.catalog import POLLUTANTS
from backend.platform.queries import rows
from backend.platform.storage import TOPICS
from backend.repositories.water import iso

REVERSE_POLLUTANTS = {metric: name for name, metric in POLLUTANTS.items()}


def readings_for_stations(session, ids):
    if not ids:
        return {}
    points = rows(session, """
        SELECT o.*,m.unit
        FROM unnest(CAST(:ids AS text[])) station(id)
        JOIN station_metrics c ON c.station_id=station.id
        JOIN metrics m ON m.id=c.metric_id
        CROSS JOIN LATERAL (
            SELECT o.* FROM observations o
            WHERE o.station_id=station.id AND o.metric_id=c.metric_id AND o.value IS NOT NULL
              AND (c.metric_id<>'precipitation' OR o.resolution='rolling_24h')
            ORDER BY o.end_at DESC,o.id DESC LIMIT 1
        ) o
    """, ids=ids)
    result = defaultdict(dict)
    for point in points:
        target = result[point["station_id"]]
        metric = point["metric_id"]
        observed_at, start_at = iso(point["end_at"]), iso(point["start_at"])
        reading = dict(
            value=point["value"], unit=point["unit"], observedAt=observed_at,
            windowStart=start_at if start_at != observed_at else None, sourceUrl=point["source_url"],
            evidence={"revisionId": point["provider_revision"] or str(point["id"]),
                      "quality": point["quality"], "sourceFlags": point["source_flags"],
                      "receivedAt": iso(point["ingested_at"])},
            condition=point["metadata"].get("condition"),
        )
        if metric not in REVERSE_POLLUTANTS:
            target[TOPICS[metric]] = reading
            continue
        flags = point["source_flags"]
        air = target.setdefault("air", {"pollutants": {}})
        air["pollutants"][REVERSE_POLLUTANTS[metric]] = dict(
            value=point["value"], unit=point["unit"], observedAt=observed_at,
            windowStart=start_at, quality=point["quality"], index=flags.get("componentIndex"),
        )
        if flags.get("officialIndex") is not None and observed_at >= air.get("observedAt", ""):
            air.update(reading, value=flags["officialIndex"], unit="",
                       incomplete=flags.get("incomplete"), assessmentVersion=flags.get("assessmentVersion"))
    for station_readings in result.values():
        if "air" in station_readings and "value" not in station_readings["air"]:
            del station_readings["air"]
    return result


def air_history(session, station):
    points = rows(session, """
        SELECT o.id,o.metric_id,o.value,o.start_at,o.end_at,o.quality,o.provider_revision
        FROM observations o WHERE o.station_id=:station AND o.end_at>=now()-interval '72 hours'
          AND o.metric_id IN ('pm25','pm10','no2','o3') AND o.value IS NOT NULL
        ORDER BY o.end_at DESC,o.id DESC LIMIT 500
    """, station=station)
    return [dict(pollutant=REVERSE_POLLUTANTS[point["metric_id"]], value=point["value"],
                 unit="µg/m³", observedAt=iso(point["end_at"]), windowStart=iso(point["start_at"]),
                 quality=point["quality"], seriesId=f'{station}:{point["metric_id"]}',
                 revisionId=point["provider_revision"] or str(point["id"])) for point in points]


def air_source_status(session):
    latest = session.execute(text("""
        SELECT status,started_at FROM source_runs WHERE source_id='uba'
        ORDER BY started_at DESC LIMIT 1
    """)).first()
    success = session.scalar(text("""
        SELECT max(finished_at) FROM source_runs WHERE source_id='uba'
          AND status IN ('succeeded','partial') AND coalesce(summary->>'rows','0')<>'0'
    """))
    if not latest:
        from backend.repositories.air_quality import air_source_status as previous_status
        return previous_status(session)
    return dict(status=latest.status, lastAttempt=iso(latest.started_at),
                lastSuccess=iso(success) if success else None)
