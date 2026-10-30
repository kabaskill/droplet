from pathlib import Path
import os
from flask import Blueprint, jsonify, request, send_file
from sqlalchemy import text
from backend.models.database import session_scope
from backend.cache.environment import cached_view
from backend.repositories.discovery import (
    search_places,
    location,
    station_rows,
    evaluate_stations,
    rank_stations,
)

bp = Blueprint("discovery", __name__)
TOPICS = {"water", "discharge", "rainfall", "temperature"}


@bp.get("/search")
def search():
    query = request.args.get("q", "")
    if len(query) > 100:
        return jsonify(code="invalid_query"), 400
    with session_scope() as session:
        data, cache = cached_view(
            session,
            ["metadata", "search", query],
            lambda: search_places(session, query),
        )
    return jsonify(places=data, meta={"cache": cache})


@bp.get("/locations/<place_id>")
def place(place_id):
    topic = request.args.get("topic", "water")
    if topic not in TOPICS:
        return jsonify(code="invalid_topic"), 400
    with session_scope() as session:
        p = location(session, place_id)
        if not p:
            return jsonify(code="unknown_place"), 404
        if request.args.get("metadata") == "1":
            return jsonify(place=p)
        from backend.services.discovery_ingestion import enqueue_weather

        enqueue_weather(session, place_id)
        rows, cache = cached_view(
            session, ["nearby", place_id], lambda: station_rows(session, place_id)
        )
        area, _ = cached_view(
            session,
            ["metadata", "boundary", p["ags"]],
            lambda: session.scalar(
                text(
                    "SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(a.geom,0.0002)) FROM discovery_areas a WHERE a.id=:ags"
                ),
                {"ags": p["ags"]},
            ),
        )
    import json

    return jsonify(
        place=p,
        boundary=json.loads(area) if area else None,
        **rank_stations(evaluate_stations(rows), topic),
        meta={"cache": cache}
    )


@bp.get("/stations")
def stations():
    topic = request.args.get("topic", "water")
    if topic not in TOPICS:
        return jsonify(code="invalid_topic"), 400
    with session_scope() as session:
        rows, cache = cached_view(
            session, ["station-map"], lambda: station_rows(session)
        )
    return jsonify(
        stations=[s for s in evaluate_stations(rows) if topic in s["products"]],
        meta={"cache": cache},
    )


@bp.get("/stations/<station_id>")
def station(station_id):
    with session_scope() as session:
        if not session.scalar(
            text("SELECT 1 FROM discovery_stations WHERE id=:id AND active"),
            {"id": station_id},
        ):
            return jsonify(code="unknown_station"), 404
        from backend.services.discovery_ingestion import enqueue_station

        enqueue_station(station_id)
        rows, cache = cached_view(
            session, ["station-map"], lambda: station_rows(session)
        )
    row = next((s for s in evaluate_stations(rows) if s["id"] == station_id), None)
    return jsonify(station=row, meta={"cache": cache})


@bp.get("/basemap.pmtiles")
def basemap():
    path = Path(
        os.getenv("GERMANY_PMTILES_PATH", ".local-data/checkpoint-5/germany.pmtiles")
    ).resolve()
    if not path.is_file():
        return jsonify(code="basemap_unavailable"), 503
    return send_file(
        path, conditional=True, mimetype="application/vnd.pmtiles", max_age=86400
    )


@bp.after_request
def headers(response):
    if not request.path.endswith(".pmtiles"):
        response.headers["Cache-Control"] = "no-store"
    return response
