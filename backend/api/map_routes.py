"""Bounded, public map discovery using the same place IDs as search."""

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
def places(bbox: str = Query(max_length=100), zoom: float = Query(default=5, ge=0, le=22)):
    bounds = map_bounds(bbox)
    with session_scope() as session:
        session.execute(text("SET LOCAL statement_timeout = '5s'"))
        # At a national/regional scale, districts must not displace their city.
        # At street scale retain villages and neighbourhoods as selectable places.
        selection = "" if zoom >= 9 else "DISTINCT ON (coalesce(nullif(ags,''),id))"
        order = "" if zoom >= 9 else "ORDER BY coalesce(nullif(ags,''),id), (name=municipality) DESC, population DESC,id"
        records = session.execute(text(f"""
            SELECT * FROM (
                SELECT {selection} {LOCATION_FIELDS} FROM discovery_locations
                WHERE active AND ST_Intersects(geom, ST_MakeEnvelope(:west,:south,:east,:north,4326))
                {order}
            ) places ORDER BY population DESC,id LIMIT 201
        """), bounds).mappings().all()
    return dict(places=[dict(row) for row in records[:200]], truncated=len(records) > 200)
