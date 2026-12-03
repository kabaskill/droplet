"""Bounded, public map discovery using the same place IDs as search."""

import json
import math

from fastapi import APIRouter, Query
from sqlalchemy import text

from backend.api.errors import fail
from backend.models.database import session_scope
from backend.repositories.discovery import LOCATION_FIELDS

map_router = APIRouter(prefix="/map", tags=["Map discovery"])


def map_bounds(bbox):
    try:
        west, south, east, north = map(float, bbox.split(","))
    except (ValueError, TypeError):
        fail(400, "invalid_bounds")
    if not (all(math.isfinite(v) for v in (west, south, east, north))
            and -180 <= west < east <= 180 and -90 <= south < north <= 90):
        fail(400, "invalid_bounds")
    return dict(west=west, south=south, east=east, north=north)


@map_router.get("/places")
def places(bbox: str = Query(max_length=100), zoom: float = Query(default=5, ge=0, le=22), topic: str = "all"):
    from backend.platform.map_summary import add_summaries
    if topic not in ("all", "water", "discharge", "rainfall", "temperature", "air"):
        fail(400, "invalid_topic")
    bounds = map_bounds(bbox)
    with session_scope() as session:
        session.execute(text("SET LOCAL statement_timeout = '5s'"))
        records = session.execute(text(f"""
            WITH municipalities AS (
                SELECT DISTINCT ON (coalesce(nullif(ags,''),id)) {LOCATION_FIELDS}
                FROM discovery_locations WHERE active
                ORDER BY coalesce(nullif(ags,''),id), (name=municipality) DESC, population DESC,id
            )
            SELECT * FROM municipalities
            WHERE longitude BETWEEN :west AND :east AND latitude BETWEEN :south AND :north
            ORDER BY population DESC,id LIMIT 201
        """), bounds).mappings().all()
        result = [dict(row) for row in records[:200]]
        add_summaries(session, result, topic)
    return dict(places=result, truncated=len(records) > 200)


@map_router.get("/stations")
def stations(bbox: str = Query(max_length=100), topic: str = "all"):
    from backend.platform.discovery import readings_for_stations
    from backend.repositories.discovery import evaluate_stations

    if topic not in ("all", "water", "discharge", "rainfall", "temperature", "air"):
        fail(400, "invalid_topic")
    bounds = map_bounds(bbox)
    with session_scope() as session:
        session.execute(text("SET LOCAL statement_timeout = '5s'"))
        records = session.execute(text("""
            SELECT id,name,source,river,products,metadata,
                ST_X(geom) AS longitude,ST_Y(geom) AS latitude,
                NULL AS "distanceKm",NULL AS "inArea"
            FROM discovery_stations
            WHERE active AND ST_Intersects(geom,ST_MakeEnvelope(:west,:south,:east,:north,4326))
                AND (:topic='all' OR products @> CAST(:products AS jsonb))
            -- Interleave providers so the cap cannot hide every river or air station.
            ORDER BY row_number() OVER (PARTITION BY source ORDER BY id),source,id LIMIT 1001
        """), bounds | dict(topic=topic, products=json.dumps([topic]))).mappings().all()
        readings = readings_for_stations(session, [r["id"] for r in records[:1000]])
        data = evaluate_stations([dict(r, readings=readings.get(r["id"], {})) for r in records[:1000]])
    return dict(stations=data, truncated=len(records) > 1000, limit=1000)
