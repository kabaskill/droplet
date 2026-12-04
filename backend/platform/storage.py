"""PostgreSQL writes for source discovery, observations and durable window coverage."""

import json
from datetime import UTC, datetime
from itertools import batched

from sqlalchemy import text

from backend.platform.catalog import POLLUTANTS
from backend.services.environment_contracts import digest

TOPICS = {"water_level": "water", "precipitation": "rainfall", "temperature": "temperature",
          "discharge": "discharge", **dict.fromkeys(POLLUTANTS.values(), "air")}

UPSERT = text("""
    INSERT INTO observations(station_id,metric_id,start_at,end_at,resolution,value,quality,
        source_url,ingested_at,metadata,source_flags,content_hash)
    SELECT :station, i.metric, i.start_at, i.end_at, i.resolution, i.value, i.quality,
        i.url, :ingested_at, i.metadata, i.flags, i.hash
    FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS i(
        metric text,start_at timestamptz,end_at timestamptz,resolution text,value float8,
        quality text,url text,metadata jsonb,flags jsonb,hash text
    )
    WHERE i.value IS NOT NULL OR EXISTS (
        SELECT FROM observations o WHERE (o.station_id,o.metric_id,o.resolution,o.start_at,o.end_at)
            =(:station,i.metric,i.resolution,i.start_at,i.end_at)
    )
    ON CONFLICT(station_id,metric_id,resolution,start_at,end_at) DO UPDATE SET
        value=excluded.value, quality=excluded.quality, source_url=excluded.source_url,
        ingested_at=excluded.ingested_at,
        metadata=excluded.metadata || CASE
          WHEN observations.metadata->>'gaugeZero' IS NOT NULL AND excluded.metadata->>'gaugeZero' IS NULL
          THEN jsonb_build_object('gaugeZero', observations.metadata->'gaugeZero') ELSE '{}'::jsonb END,
        source_flags=excluded.source_flags,
        content_hash=excluded.content_hash, provider_revision=NULL
    WHERE observations.content_hash IS DISTINCT FROM excluded.content_hash
      AND ((observations.quality<>'validated'
               AND coalesce(observations.source_flags->>'archiveQuality','')<>'validated')
         OR excluded.quality='validated' OR excluded.source_flags->>'archiveQuality'='validated')
""")


def store_catalog(session, source, stations, now):
    for item in stations:
        station = f"{source}:{item.provider_id}"
        # Coordinates and the provider's active dates are exposed. The live
        # payload in 'series' is used only to interpret incoming gauge records.
        metadata = {key: value for key, value in item.metadata.items() if key != "series"}
        metrics = {metric for options in item.datasets.values() for metric in options}
        topics = sorted({TOPICS[metric] for metric in metrics} | ({"air"} if source == "uba" else set()))
        params = dict(id=station, source=source, provider_id=item.provider_id, name=item.name,
                      lon=item.longitude, lat=item.latitude, active=item.active, now=now,
                      metadata=json.dumps(metadata), products=json.dumps(topics), river=metadata.get("river"))
        session.execute(text("""
            INSERT INTO monitoring_stations(id,source_id,provider_id,name,geom,active,metadata,seen_at)
            VALUES(:id,:source,:provider_id,:name,ST_SetSRID(ST_MakePoint(:lon,:lat),4326)::geography,
                   :active,CAST(:metadata AS jsonb),:now)
            ON CONFLICT (id) DO UPDATE SET name=excluded.name, geom=excluded.geom,
                active=excluded.active, metadata=excluded.metadata, seen_at=excluded.seen_at
        """), params)
        session.execute(text("""
            INSERT INTO discovery_stations(id,name,source,river,geom,products,checked_at,active,metadata)
            VALUES(:id,:name,:source,:river,ST_SetSRID(ST_MakePoint(:lon,:lat),4326),
                CAST(:products AS jsonb),:now,:active,CAST(:metadata AS jsonb))
            ON CONFLICT (id) DO UPDATE SET name=excluded.name,river=excluded.river,geom=excluded.geom,
                products=excluded.products,checked_at=excluded.checked_at,active=excluded.active,metadata=excluded.metadata,
                observation_generation=discovery_stations.observation_generation + CASE WHEN
                    ROW(discovery_stations.name,discovery_stations.river,discovery_stations.geom,
                        discovery_stations.products,discovery_stations.active,discovery_stations.metadata)
                    IS DISTINCT FROM ROW(excluded.name,excluded.river,excluded.geom,
                        excluded.products,excluded.active,excluded.metadata)
                    THEN 1 ELSE 0 END
        """), params)
        for dataset, options in item.datasets.items():
            register_metrics(session, station, dataset, options)
    # A gauge that disappears from the provider's full valid catalogue remains queryable.
    if source == "pegelonline" and len(stations) >= 100:
        session.execute(text("UPDATE monitoring_stations SET active=false WHERE source_id=:source AND seen_at<:now"),
                        {"source": source, "now": now})
        session.execute(text("UPDATE discovery_stations SET active=false WHERE source=:source AND checked_at<:now"),
                        {"source": source, "now": now})



def register_metrics(session, station, dataset, metrics):
    if metrics:
        session.execute(text("""
            INSERT INTO station_metrics(station_id,metric_id,dataset) VALUES (:station,:metric,:dataset)
            ON CONFLICT DO NOTHING
        """), [dict(station=station, metric=metric, dataset=dataset) for metric in sorted(set(metrics))])


def store_samples(session, station, dataset, samples):
    register_metrics(session, station, dataset, [point.metric for point in samples if point.value is not None])
    records, conflicts = {}, set()
    for point in samples:
        metadata = {key: value for key, value in point.metadata.items() if key != "archiveHash"}
        fingerprint = digest([point.value, point.quality, metadata, point.flags])
        key = (point.metric, point.start, point.end, point.resolution)
        if key in records and records[key]["hash"] != fingerprint:
            conflicts.add(key)
        records[key] = dict(metric=point.metric, start_at=point.start.isoformat(), end_at=point.end.isoformat(),
                            resolution=point.resolution, value=point.value, quality=point.quality,
                            url=point.url, metadata=point.metadata, flags=point.flags, hash=fingerprint)
    for key in conflicts:
        del records[key]
    now = datetime.now(UTC)
    changed = 0
    for group in batched(records.values(), 1000):
        result = session.execute(UPSERT, dict(station=station, rows=json.dumps(group, allow_nan=False), ingested_at=now))
        changed += result.rowcount
    if changed:
        session.execute(text("""
            UPDATE discovery_stations SET observation_generation=observation_generation+1 WHERE id=:station
        """), {"station": station})
    return sum(row["value"] is not None for row in records.values()), len(conflicts)


def record_window(session, station, dataset, start, end, status, rows=0, detail=None, *, backfill=False):
    session.execute(text("""
        INSERT INTO synchronization_windows(station_id,dataset,start_at,end_at,succeeded_at,status,rows,detail,backfill)
        VALUES(:station,:dataset,:start,:end,CASE WHEN :status IN ('observed','partial') THEN now() END,
            :status,:rows,:detail,:backfill)
        ON CONFLICT(station_id,dataset,start_at,end_at) DO UPDATE SET
            attempted_at=now(), succeeded_at=coalesce(excluded.succeeded_at,synchronization_windows.succeeded_at),
            status=excluded.status,rows=excluded.rows,attempts=synchronization_windows.attempts+1,
            detail=excluded.detail,backfill=(synchronization_windows.backfill OR excluded.backfill)
    """), dict(station=station, dataset=dataset, start=start, end=end, status=status,
               rows=rows, detail=detail, backfill=backfill))
