import os
from datetime import UTC, datetime
from pathlib import Path
from fastapi import APIRouter
from pydantic import BaseModel
from uuid import UUID
from fastapi.responses import FileResponse
from backend.api.errors import fail
from backend.api.map_routes import map_router
from backend.cache.cities import TOPICS, city_snapshot, project_snapshot
from backend.cache.popularity import record_visit
from backend.platform.discovery import air_history as read_air_history, air_source_status
from sqlalchemy import text
from backend.models.database import session_scope
from backend.repositories.discovery import (
    search_places,
    location,
    station_rows,
    evaluate_stations,
)

discovery_router = APIRouter(prefix="/api/discovery", tags=["Place discovery"])
discovery_router.include_router(map_router)


class CityVisit(BaseModel):
    sessionId: UUID


@discovery_router.post("/locations/{place_id}/visit", status_code=204)
def visit(place_id: str, body: CityVisit):
    if len(place_id) > 100:
        fail(400, "invalid_place")
    with session_scope() as session:
        record_visit(session, place_id, str(body.sessionId))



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
        now = datetime.now(UTC)

        snapshot, cache = city_snapshot(session, p)
        data = project_snapshot(snapshot, topic, now)
        checks = session.execute(text("""
            SELECT DISTINCT ON (source_id) source_id, started_at, finished_at, status
            FROM source_runs WHERE mode='sync' ORDER BY source_id, started_at DESC
        """)).mappings()
        provider_checks = {
            row["source_id"]: dict(startedAt=row["started_at"], finishedAt=row["finished_at"], status=row["status"])
            for row in checks
        }
        source_status = air_source_status(session) if topic in {"air", "all"} else None
    return dict(place=p, boundary=snapshot["boundary"], **data,
                meta={"cache": cache["status"], "source": source_status, "providerChecks": provider_checks})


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
        os.getenv("GERMANY_PMTILES_PATH", ".local-data/maps/germany.pmtiles")
    ).resolve()
    if not path.is_file():
        fail(503, "basemap_unavailable")
    return FileResponse(
        path, media_type="application/vnd.pmtiles", headers={"Cache-Control": "public, max-age=86400"}
    )
