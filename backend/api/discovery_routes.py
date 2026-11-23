import json
import os
from pathlib import Path
from fastapi import APIRouter
from fastapi.responses import FileResponse
from backend.api.errors import fail
from backend.platform.discovery import air_history as read_air_history, air_source_status
from sqlalchemy import text
from backend.models.database import session_scope
from backend.repositories.discovery import (
    search_places,
    location,
    station_rows,
    evaluate_stations,
    rank_stations,
    summarize_topics,
)

discovery_router = APIRouter(prefix="/api/discovery", tags=["Place discovery"])
TOPICS = ("water", "discharge", "rainfall", "temperature", "air")


@discovery_router.get("/search")
def search(q: str = ""):
    query = q
    if len(query) > 100:
        fail(400, "invalid_query")
    with session_scope() as session:
        data = search_places(session, query)
    return dict(places=data, meta={"cache": "bypass"})


@discovery_router.get("/locations/{place_id}")
def place(place_id: str, topic: str = "water", metadata: str = ""):
    if topic != "all" and topic not in TOPICS:
        fail(400, "invalid_topic")
    with session_scope() as session:
        p = location(session, place_id)
        if not p:
            fail(404, "unknown_place")
        if metadata == "1":
            return dict(place=p)
        stations = evaluate_stations(station_rows(session, place_id))
        source_status = air_source_status(session) if topic in {"air", "all"} else None
        area = session.scalar(text("""
            SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom,0.0002))
            FROM discovery_areas WHERE id=:ags
        """), {"ags": p["ags"]})
    data = summarize_topics(stations, TOPICS) if topic == "all" else rank_stations(stations, topic)
    return dict(
        place=p,
        boundary=json.loads(area) if area else None,
        **data,
        meta={"cache": "bypass", "source": source_status}
    )


@discovery_router.get("/stations/{station_id}")
def station(station_id: str):
    with session_scope() as session:
        if not session.scalar(
            text("SELECT 1 FROM discovery_stations WHERE id=:id AND active"),
            {"id": station_id},
        ):
            fail(404, "unknown_station")
        rows = station_rows(session, station_id=station_id)
    row = next((s for s in evaluate_stations(rows) if s["id"] == station_id), None)
    return dict(station=row, meta={"cache": "bypass"})


@discovery_router.get("/stations/{station_id}/air-history")
def air_history(station_id: str):
    if not station_id.startswith("uba:"):
        fail(404, "unknown_station")
    with session_scope() as session:
        if not session.scalar(text("SELECT 1 FROM discovery_stations WHERE id=:id AND source='uba'"), {"id": station_id}):
            fail(404, "unknown_station")
        rows = read_air_history(session, station_id)
    return dict(points=rows, meta={"cache": "bypass"})


@discovery_router.get("/basemap.pmtiles")
def basemap():
    path = Path(
        os.getenv("GERMANY_PMTILES_PATH", ".local-data/checkpoint-5/germany.pmtiles")
    ).resolve()
    if not path.is_file():
        fail(503, "basemap_unavailable")
    return FileResponse(
        path, media_type="application/vnd.pmtiles", headers={"Cache-Control": "public, max-age=86400"}
    )
