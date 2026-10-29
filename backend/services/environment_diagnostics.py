"""Local operator CLI. No public diagnostics route or professional entitlement."""
import json
from datetime import UTC, datetime

from sqlalchemy import Text, cast, func, select

from backend.models.environment import EvidenceRevision, IngestionRun, SourceCheck, ValidationIssue
from backend.repositories.environment import generation
from backend.repositories.water import DISCOVERY_REGIONS, current_conditions, iso
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, POLICIES


def diagnostics(session):
    from backend.repositories.weather_expansion import region_temperature
    now = datetime.now(UTC)
    raw_bytes = session.scalar(select(func.coalesce(func.sum(func.length(cast(EvidenceRevision.original, Text))), 0)))
    return {
        "apiVersion": API_VERSION, "viewVersion": VIEW_VERSION, "interpretationVersion": INTERPRETATION_VERSION,
        "generation": generation(session), "policies": POLICIES,
        "evidenceRevisions": session.scalar(select(func.count()).select_from(EvidenceRevision)),
        "validationIssues": session.scalar(select(func.count()).select_from(ValidationIssue)),
        "approximateRawJsonBytes": raw_bytes, "rawBudgetExceeded": raw_bytes > 2 * 1024**3,
        "recentRuns": [dict(id=r.id, product=r.product, status=r.status, accepted=r.accepted,
            rejected=r.rejected, startedAt=iso(r.started_at), finishedAt=iso(r.finished_at) if r.finished_at else None,
            failures=r.failures) for r in session.scalars(select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(10))],
        "checks": [dict(product=r.product, placeId=r.place_id, status=r.status,
            lastAttempt=iso(r.last_attempt), lastSuccess=iso(r.last_success) if r.last_success else None,
            lastFailure=iso(r.last_failure) if r.last_failure else None) for r in session.scalars(select(SourceCheck))],
        "evidenceAge": [{"placeId": key, **{topic: {field: payload[topic][field] for field in ("status", "ageMinutes")}
            for topic in ("water", "rainfall", "temperature")}} for key in DISCOVERY_REGIONS
            for payload in [{**current_conditions(session, key, now), "temperature": region_temperature(session, key, now)}]],
    }


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(".env.local")
    from backend.models.database import session_scope
    from backend.cache.environment import client
    from redis.exceptions import RedisError
    with session_scope() as session:
        result = diagnostics(session)
    try:
        redis = client()
        result["redis"] = {"reachable": redis.ping(), "environmentEntries": sum(1 for _ in redis.scan_iter("droplet:environment:*"))}
    except RedisError:
        result["redis"] = {"reachable": False, "mode": "database_bypass"}
    print(json.dumps(result, indent=2))
