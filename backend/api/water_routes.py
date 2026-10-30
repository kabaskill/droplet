from datetime import UTC, datetime, timedelta

from flask import Blueprint, g, jsonify, request

from backend.auth.decorators import require_auth
from backend.models.database import session_scope
from backend.repositories.water import (
    DISCOVERY_REGIONS,
)
from backend.repositories.weather_expansion import expanded_history as observation_history

from backend.cache.environment import cached_view
from backend.services.environment_views import load_overview, evaluate_overview
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION

water_bp = Blueprint("water", __name__)


@water_bp.get('/regions/<region_id>/gauges')
def nearby_gauge_options(region_id):
    if region_id not in DISCOVERY_REGIONS:
        return jsonify(code='unknown_region'), 404
    from backend.repositories.weather_expansion import gauge_options
    with session_scope() as session:
        payload, cache = cached_view(session, ['gauges', region_id], lambda: gauge_options(session, region_id, datetime.now(UTC)))
        return jsonify(gauges=payload, meta={'cache': cache})


@water_bp.get('/gauges/<station_id>')
def gauge(station_id):
    from backend.repositories.weather_expansion import gauge_payload
    from backend.repositories.water import freshness
    now = datetime.now(UTC)
    with session_scope() as session:
        payload, cache = cached_view(session, ['gauge', station_id], lambda: gauge_payload(session, f'pegelonline:{station_id}', now), now=now)
        if not payload:
            return jsonify(code='unknown_gauge'), 404
        for family in ('water', 'discharge'):
            stamp = payload[family]['observedAt']
            payload[family].update(freshness(datetime.fromisoformat(stamp) if stamp else None, now))
        return jsonify(**payload, meta={'cache': cache})


def _gauge_history(station_id, private):
    from backend.repositories.weather_expansion import gauge_history
    now = datetime.now(UTC)
    try:
        if private:
            start, end, interval = history_range(request.args, now)
        else:
            if request.args:
                return jsonify(code='recent_fixed_window'), 400
            end = now.replace(second=0, microsecond=0)
            start, interval = end - timedelta(hours=24), 'hour'
    except ValueError:
        return jsonify(code='invalid_history_range'), 400
    with session_scope() as session:
        payload, cache = cached_view(session, ['gauge-history', station_id, start.isoformat(), end.isoformat(), interval],
            lambda: gauge_history(session, f'pegelonline:{station_id}', start, end, interval),
            subject=g.current_user['subject'] if private else None)
        return jsonify(**payload, meta={'cache': cache})


@water_bp.get('/gauges/<station_id>/recent')
def gauge_recent(station_id):
    return _gauge_history(station_id, False)


@water_bp.get('/gauges/<station_id>/history')
@require_auth()
def gauge_extended_history(station_id):
    return _gauge_history(station_id, True)


@water_bp.get("/metadata")
def metadata():
    from sqlalchemy import select
    from backend.models.environment import Place, PlaceAssociation
    with session_scope() as session:
        def load():
            return {"places": [dict(id=p.id, kind=p.kind, name=p.name, adminCode=p.admin_code,
                latitude=p.latitude, longitude=p.longitude, metadataVersion=p.metadata_version)
                for p in session.scalars(select(Place).order_by(Place.id))],
                "associations": [dict(id=a.id, placeId=a.place_id, topic=a.topic, entityId=a.entity_id,
                    state=a.state, method=a.method, scope=a.scope, version=a.version, candidates=a.candidates,
                    reason=a.reason, distanceKm=a.distance_km, evidenceRef=a.evidence_ref)
                    for a in session.scalars(select(PlaceAssociation).where(PlaceAssociation.valid_to.is_(None)))]}
        payload, cache = cached_view(session, ["metadata"], load)
        return jsonify({**payload, "meta": {"apiVersion": API_VERSION, "cache": cache}})


@water_bp.after_request
def prevent_shared_history_cache(response):
    # Account responses must never enter public intermediary/browser persistence caches.
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Authorization"
    response.headers["X-Droplet-API-Version"] = API_VERSION
    response.headers["X-Droplet-View-Version"] = VIEW_VERSION
    return response


@water_bp.get("/regions")
def regions():
    now = datetime.now(UTC)
    with session_scope() as session:
        payload, cache = cached_view(session, ["map"], lambda: [
            load_overview(session, region_id, now) for region_id in DISCOVERY_REGIONS], now=now)
        return jsonify([evaluate_overview(row, now, cache) for row in payload])


@water_bp.get("/regions/<region_id>")
def region(region_id):
    if region_id not in DISCOVERY_REGIONS:
        return jsonify(code="unknown_region", error="Unknown region"), 404
    with session_scope() as session:
        now = datetime.now(UTC)
        payload, cache = cached_view(session, ["overview", region_id],
            lambda: load_overview(session, region_id, now), now=now)
        return jsonify(evaluate_overview(payload, now, cache))


@water_bp.get("/regions/<region_id>/recent")
def recent(region_id):
    if region_id not in DISCOVERY_REGIONS:
        return jsonify(code="unknown_region", error="Unknown region"), 404
    # Ignore no user-controlled historical offsets: guests can only access the latest day.
    if request.args:
        return jsonify(code="recent_fixed_window", error="Recent history always covers the last 24 hours"), 400
    end = datetime.now(UTC)
    with session_scope() as session:
        # Quantize the moving query bound to one minute; keep the actual range explicit.
        end = end.replace(second=0, microsecond=0)
        payload, cache = cached_view(session, ["recent", region_id, end.isoformat()],
            lambda: observation_history(session, region_id, end - timedelta(hours=24), end, "hour", details=False))
        return jsonify({**payload, "meta": {"apiVersion": API_VERSION, "cache": cache}})


@water_bp.get("/regions/<region_id>/details")
@require_auth()
def details(region_id):
    if region_id not in DISCOVERY_REGIONS:
        return jsonify(code="unknown_region", error="Unknown region"), 404
    with session_scope() as session:
        now = datetime.now(UTC)
        payload, cache = cached_view(session, ["details", region_id],
            lambda: load_overview(session, region_id, now, details=True), subject=g.current_user["subject"], now=now)
        return jsonify(evaluate_overview(payload, now, cache))


@water_bp.get("/regions/<region_id>/history")
@require_auth()
def history(region_id):
    if region_id not in DISCOVERY_REGIONS:
        return jsonify(code="unknown_region", error="Unknown region"), 404
    try:
        start, end, interval = history_range(request.args, datetime.now(UTC))
    except ValueError as error:
        return jsonify(code="invalid_history_range", error=str(error)), 400
    with session_scope() as session:
        payload, cache = cached_view(session, ["history", region_id, start.isoformat(), end.isoformat(), interval],
            lambda: observation_history(session, region_id, start, end, interval), subject=g.current_user["subject"])
        return jsonify({**payload, "meta": {"apiVersion": API_VERSION, "cache": cache}})


def history_range(args, now):
    if set(args) - {"start", "end", "interval"}:
        raise ValueError("Unsupported history parameter")
    interval = args.get("interval", "hour")
    if interval not in {"hour", "day"}:
        raise ValueError("interval must be hour or day")

    def parse(value):
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("History dates must include a timezone")
        return stamp.astimezone(UTC)

    try:
        end = parse(args["end"]) if "end" in args else now.replace(second=0, microsecond=0)
        start = parse(args["start"]) if "start" in args else end - timedelta(days=7)
    except (ValueError, TypeError):
        raise ValueError("Use ISO timestamps with timezone for start and end") from None
    max_days = 31 if interval == "hour" else 366
    if end > now or start >= end or end - start > timedelta(days=max_days):
        raise ValueError(f"Choose a past range of at most {max_days} days")
    return start, end, interval


@water_bp.route("/places", methods=["GET"])
@require_auth()
def places():
    from sqlalchemy import select
    from backend.models.water import SavedPlace
    with session_scope() as session:
        rows = session.scalars(select(SavedPlace).where(SavedPlace.user_subject == g.current_user["subject"])).all()
        return jsonify([{"regionId": row.region_id, "isDefault": row.is_default} for row in rows])


@water_bp.route("/places/<region_id>", methods=["PUT", "DELETE"])
@require_auth()
def save_place(region_id):
    from sqlalchemy import select, update, text
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from backend.models.water import SavedPlace
    if region_id not in DISCOVERY_REGIONS:
        from backend.repositories.discovery import location
        with session_scope() as session:
            if session.get_bind().dialect.name != 'postgresql' or not location(session, region_id):
                return jsonify(code="unknown_region", error="Unknown region"), 404
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict) or set(body) - {"isDefault"} or ("isDefault" in body and not isinstance(body["isDefault"], bool)):
        return jsonify(code="invalid_place_request", error="isDefault must be a boolean"), 400
    subject = g.current_user["subject"]
    with session_scope() as session:
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql":
            session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:subject, 0))"), {"subject": subject})
        row = session.get(SavedPlace, (subject, region_id))
        if request.method == "DELETE":
            if row:
                session.delete(row)
            return jsonify(status="removed")
        default = body.get("isDefault", row.is_default if row else False)
        if default:
            session.execute(update(SavedPlace).where(SavedPlace.user_subject == subject).values(is_default=False))
        insert = pg_insert if dialect == "postgresql" else sqlite_insert
        statement = insert(SavedPlace).values(user_subject=subject, region_id=region_id, is_default=default)
        session.execute(statement.on_conflict_do_update(index_elements=["user_subject", "region_id"], set_={"is_default": default}))
        return jsonify(regionId=region_id, isDefault=default)
