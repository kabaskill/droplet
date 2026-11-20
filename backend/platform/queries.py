"""Bounded, database-only queries shared by public and compatibility endpoints."""

from sqlalchemy import text


def rows(session, sql, **params):
    return [dict(row) for row in session.execute(text(sql), params).mappings()]


STATION_FIELDS = """
    s.id,s.source_id,s.provider_id,s.name,s.active,s.metadata,s.seen_at,
    ST_X(s.geom::geometry) longitude,ST_Y(s.geom::geometry) latitude,
    ARRAY(SELECT metric_id FROM station_metrics WHERE station_id=s.id ORDER BY metric_id) metrics
"""
OBSERVATION_FIELDS = """
    o.id,o.station_id,o.metric_id,s.source_id,o.resolution,o.start_at,o.end_at,
    o.value,m.unit,o.quality,o.source_url,o.ingested_at,o.metadata,o.source_flags,
    o.content_hash,o.original_value,o.original_unit,o.provider_revision,o.revision,d.attribution
"""


def station(session, station_id):
    matches = rows(session, f"SELECT {STATION_FIELDS} FROM monitoring_stations s WHERE s.id=:id", id=station_id)
    return matches[0] if matches else None


def geo_parameters(latitude, longitude, radius_km):
    return dict(lat=latitude, lon=longitude, radius=radius_km * 1000 if radius_km is not None else None)


def stations(session, source, metric, active, limit, offset, **geo):
    point = "ST_SetSRID(ST_MakePoint(:lon,:lat),4326)::geography"
    distance = f"ST_Distance(s.geom,{point})/1000" if geo["lat"] is not None else "NULL::float8"
    nearby = f"AND ST_DWithin(s.geom,{point},:radius)" if geo["lat"] is not None else ""
    return rows(session, f"""
        SELECT {STATION_FIELDS}, {distance} distance_km FROM monitoring_stations s
        WHERE (CAST(:source AS text) IS NULL OR s.source_id=:source)
          AND (CAST(:active AS boolean) IS NULL OR s.active=:active)
          AND (CAST(:metric AS text) IS NULL OR EXISTS (
              SELECT FROM station_metrics sm WHERE sm.station_id=s.id AND sm.metric_id=:metric
          )) {nearby}
        ORDER BY distance_km NULLS LAST,s.id LIMIT :limit OFFSET :offset
    """, source=source, metric=metric, active=active, limit=limit, offset=offset, **geo)


def observations(session, filters, limit, cursor, order, **geo):
    ordered = "ASC" if order == "asc" else "DESC"
    operator = ">" if order == "asc" else "<"
    nearby = ("AND ST_DWithin(s.geom,ST_SetSRID(ST_MakePoint(:lon,:lat),4326)::geography,:radius)"
              if geo["lat"] is not None else "")
    after = f"AND (o.end_at,o.id) {operator} (:cursor_end,:cursor_id)" if cursor else ""
    return rows(session, f"""
        SELECT {OBSERVATION_FIELDS} FROM observations o
        JOIN monitoring_stations s ON s.id=o.station_id JOIN metrics m ON m.id=o.metric_id
        JOIN data_sources d ON d.id=s.source_id
        WHERE o.end_at>=:start AND o.end_at<=:end
          AND (CAST(:metric AS text) IS NULL OR o.metric_id=:metric)
          AND (CAST(:station AS text) IS NULL OR o.station_id=:station)
          AND (CAST(:source AS text) IS NULL OR s.source_id=:source)
          AND (CAST(:resolution AS text) IS NULL OR o.resolution=:resolution)
          {nearby} {after}
        ORDER BY o.end_at {ordered},o.id {ordered} LIMIT :limit
    """, **filters, limit=limit, cursor_end=cursor[0] if cursor else None,
        cursor_id=cursor[1] if cursor else None, **geo)


def trends(session, filters):
    return rows(session, """
        WITH selected AS (
          SELECT o.*, CASE WHEN o.metric_id='water_level' THEN NULLIF(o.metadata->'gaugeZero','null'::jsonb) END gauge_zero,
            NULLIF(o.metadata->'stationLocation','null'::jsonb) station_configuration,
            CASE WHEN o.metric_id='precipitation' AND o.resolution='hourly'
                THEN o.end_at - interval '1 microsecond' ELSE o.end_at END bucket_stamp
          FROM observations o
          WHERE o.station_id=:station AND o.metric_id=:metric AND o.resolution=:resolution
            AND o.end_at>=:start AND o.end_at<=:end AND o.value IS NOT NULL
        )
        SELECT date_trunc('day',bucket_stamp,'UTC') AS "day", gauge_zero, station_configuration, count(*) samples,
          min(value) minimum,max(value) maximum, bool_and(quality='validated') all_validated,
          CASE WHEN :metric='precipitation' AND :resolution='hourly' AND count(*)=24
            AND bool_and(start_at=end_at-interval '1 hour') AND count(distinct end_at)=24
            AND max(end_at)-min(end_at)=interval '23 hours'
            AND min(end_at)=date_trunc('day',min(end_at),'UTC')+interval '1 hour'
            THEN round(sum(value)::numeric, 3)::float8 END total
        FROM selected GROUP BY "day",gauge_zero,station_configuration ORDER BY "day",gauge_zero,station_configuration
    """, **filters)


def coverage(session, station_id, metric, start, end, limit, offset):
    params = dict(station=station_id, metric=metric, start=start, end=end, limit=limit, offset=offset)
    series = rows(session, """
        SELECT o.metric_id,o.resolution,min(o.end_at) first_observed,max(o.end_at) last_observed,
            max(o.ingested_at) last_ingested,count(*) observations
        FROM observations o WHERE o.station_id=:station AND o.value IS NOT NULL
          AND (CAST(:metric AS text) IS NULL OR o.metric_id=:metric)
          AND o.end_at>=:start AND o.end_at<=:end
        GROUP BY o.metric_id,o.resolution ORDER BY o.metric_id,o.resolution
    """, **params)
    windows = rows(session, """
        SELECT w.dataset,w.start_at,w.end_at,w.attempted_at,w.succeeded_at,w.status,w.rows,w.attempts,w.detail
        FROM synchronization_windows w
        WHERE w.station_id=:station AND w.end_at>=:start AND w.start_at<=:end
          AND (CAST(:metric AS text) IS NULL OR EXISTS (
              SELECT FROM station_metrics sm WHERE sm.station_id=w.station_id
                AND sm.metric_id=:metric AND sm.dataset=w.dataset
          ))
        ORDER BY w.end_at DESC,w.start_at DESC,w.dataset LIMIT :limit OFFSET :offset
    """, **params)
    return series, windows
