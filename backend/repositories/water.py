"""Read/write measured observations without consulting legacy snapshot history."""

import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.domain.regions import STATE_REGIONS
from backend.models.water import RainfallObservation, WaterObservation

DISCOVERY_REGIONS = {region["id"]: region for region in STATE_REGIONS}


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def iso(value: datetime) -> str:
    return utc(value).isoformat()


def persist_observations(
    session: Session, batch: dict, now: datetime, retention_days: int = 395, overwrite: bool = True,
    *, run_id: str | None = None, families=None
) -> dict:
    from backend.models.environment import ObservationLink, ValidationIssue
    from backend.repositories.environment import write_lock, record_revision, associate_latest, invalidate
    from backend.services.environment_contracts import PRODUCTS, validate_observation
    write_lock(session)
    insert = {"postgresql": postgres_insert, "sqlite": sqlite_insert}[
        session.get_bind().dialect.name
    ]
    counts = {"water": 0, "rainfall": 0, "deleted": 0, "rejected": 0}
    touched = set()
    for kind, model, time_column in (
        ("water", WaterObservation, "observed_at"),
        ("rainfall", RainfallObservation, "window_end"),
    ):
        if families is not None and kind not in families:
            continue
        for raw in batch[kind]:
            try:
                if raw.get("region_id") not in DISCOVERY_REGIONS:
                    raise ValueError("unknown_place")
                validate_observation(kind, raw, now)
            except (ValueError, TypeError, AttributeError) as error:
                counts["rejected"] += 1
                session.add(ValidationIssue(run_id=run_id, product=PRODUCTS[kind],
                    place_id=raw.get("region_id"), code=str(error)[:64],
                    record_hash=hashlib.sha256(repr(raw).encode()).hexdigest(), recorded_at=now))
                continue
            values = {key: value for key, value in raw.items() if key != "_evidence"}
            existing = session.scalars(select(model).where(model.region_id == values["region_id"],
                model.station_id == values["station_id"], getattr(model, time_column) == values[time_column])).first()
            if existing and not overwrite:
                continue
            statement = insert(model).values(**values)
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=["region_id", "station_id", time_column],
                    set_={
                        key: getattr(statement.excluded, key)
                        for key in values
                        if key not in {"region_id", "station_id", time_column}
                    },
                ) if overwrite else statement.on_conflict_do_nothing(
                    index_elements=["region_id", "station_id", time_column]
                )
            )
            session.expire_all()
            row = session.scalars(select(model).where(model.region_id == values["region_id"],
                model.station_id == values["station_id"], getattr(model, time_column) == values[time_column])).one()
            record_revision(session, kind, row, evidence=raw.get("_evidence"), run_id=run_id)
            touched.add((kind, values["region_id"]))
            counts[kind] += 1
        if retention_days > 0:
            old_ids = select(model.id).where(getattr(model, time_column) < now - timedelta(days=retention_days))
            session.execute(delete(ObservationLink).where(ObservationLink.family == kind,
                ObservationLink.observation_id.in_(old_ids)))
            result = session.execute(
                delete(model).where(
                    getattr(model, time_column) < now - timedelta(days=retention_days)
                ).execution_options(synchronize_session=False)
            )
            counts["deleted"] += result.rowcount or 0
    for kind, region_id in touched:
        model, column = (WaterObservation, WaterObservation.observed_at) if kind == "water" else (RainfallObservation, RainfallObservation.window_end)
        associate_latest(session, region_id, kind, latest_for_region(session, model, region_id, column), now)
    if any(counts.values()):
        session.flush()
        invalidate(session, families=families or ('water', 'rainfall'))
    return counts


def freshness(stamp: datetime | None, now: datetime, current_hours: int = 2) -> dict:
    if stamp is None:
        return {"status": "unavailable", "ageMinutes": None}
    seconds = (utc(now) - utc(stamp)).total_seconds()
    age = max(0, int(seconds / 60))
    return {
        "status": "current" if -300 <= seconds <= current_hours * 3600 else "stale",
        "ageMinutes": age,
    }


def latest_for_region(session: Session, model, region_id: str, column):
    return session.scalars(
        select(model)
        .where(model.region_id == region_id)
        .order_by(column.desc(), model.received_at.desc(), model.id.desc())
        .limit(1)
    ).first()
