"""Read/write measured observations without consulting legacy snapshot history."""

import hashlib
import json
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


def station(row) -> dict:
    return {
        "id": row.station_id,
        "name": row.station_name,
        "latitude": row.latitude,
        "longitude": row.longitude,
    }


def mean_comparison(row: WaterObservation, code="MW") -> dict | None:
    # MW is the published historical mean, never an average across different gauges.
    for reference in row.references:
        valid_from = reference.get("validFrom")
        if valid_from:
            try:
                if utc(datetime.fromisoformat(valid_from.replace("Z", "+00:00"))) > utc(row.observed_at):
                    continue
            except (ValueError, TypeError):
                continue
        if reference.get("shortname") == code and reference.get("unit") == "cm":
            return {
                "meanCm": reference["value"],
                "differenceCm": round(row.level_cm - reference["value"], 2),
                "periodStart": reference.get("timespanStart"),
                "periodEnd": reference.get("timespanEnd"),
            }
    return None


def water_payload(row: WaterObservation | None, now: datetime, details=False) -> dict:
    if row is None:
        return {
            **freshness(None, now),
            "levelCm": None,
            "observedAt": None,
            "condition": "unknown",
            "station": None,
            "source": None,
        }
    result = {
        **freshness(row.observed_at, now),
        "levelCm": row.level_cm,
        "observedAt": iso(row.observed_at),
        "condition": row.condition,
        "station": {**station(row), "waterBody": row.water_body},
        "source": {"name": "PEGELONLINE", "url": row.source_url},
        "provenance": "observed",
        "meanComparison": mean_comparison(row),
        "referenceComparisons": [{"code": code, **value} for code in ("MNW", "MW", "MHW")
                                 if (value := mean_comparison(row, code))],
        "references": row.references,
        "tidal": any(r.get("shortname") in {"MThw", "MTnw"} for r in row.references),
    }
    if details:
        result.update(gaugeZero=row.gauge_zero, references=row.references)
    return result


def rain_payload(row: RainfallObservation | None, now: datetime) -> dict:
    if row is None:
        return {
            **freshness(None, now),
            "totalMm": None,
            "windowStart": None,
            "windowEnd": None,
            "station": None,
            "source": None,
        }
    # DWD's recent hourly archive is typically published daily, unlike live gauges.
    return {
        **freshness(row.window_end, now, current_hours=36),
        "totalMm": row.total_mm,
        "windowStart": iso(row.window_start),
        "windowEnd": iso(row.window_end),
        "station": station(row),
        "source": {"name": "DWD CDC", "url": row.source_url},
        "provenance": "observed",
        "hoursCovered": 24,
    }


def latest_for_region(session: Session, model, region_id: str, column):
    return session.scalars(
        select(model)
        .where(model.region_id == region_id)
        .order_by(column.desc(), model.received_at.desc(), model.id.desc())
        .limit(1)
    ).first()


def recent_change(
    session: Session, row: WaterObservation | None, now: datetime
) -> dict | None:
    if (
        row is None
        or not row.gauge_zero
        or not row.gauge_zero.get("validFrom")
        or freshness(row.observed_at, now)["status"] != "current"
    ):
        return None
    try:
        if utc(datetime.fromisoformat(row.gauge_zero["validFrom"].replace("Z", "+00:00"))) > utc(row.observed_at):
            return None
    except (ValueError, TypeError):
        return None
    target = utc(row.observed_at) - timedelta(hours=24)
    candidates = session.scalars(
        select(WaterObservation).where(
            WaterObservation.region_id == row.region_id,
            WaterObservation.station_id == row.station_id,
            WaterObservation.observed_at >= target - timedelta(hours=1),
            WaterObservation.observed_at <= target + timedelta(hours=1),
        )
    ).all()
    from backend.repositories.environment import evidence_metadata
    current_evidence = evidence_metadata(session, "water", row)
    candidates = [
        candidate for candidate in candidates
        if candidate.gauge_zero == row.gauge_zero
        and utc(datetime.fromisoformat(row.gauge_zero["validFrom"].replace("Z", "+00:00"))) <= utc(candidate.observed_at)
        and current_evidence
        and (baseline_evidence := evidence_metadata(session, "water", candidate))
        and baseline_evidence["seriesId"] == current_evidence["seriesId"]
    ]
    if not candidates:
        return None
    baseline = min(
        candidates,
        key=lambda candidate: (abs((utc(candidate.observed_at) - target).total_seconds()), utc(candidate.observed_at)),
    )
    return {
        "deltaCm": round(row.level_cm - baseline.level_cm, 2),
        "from": iso(baseline.observed_at),
        "to": iso(row.observed_at),
        "elapsedHours": round(
            (utc(row.observed_at) - utc(baseline.observed_at)).total_seconds() / 3600, 2
        ),
        "evidenceRefs": [evidence_metadata(session, "water", baseline), evidence_metadata(session, "water", row)],
    }


def current_conditions(
    session: Session, region_id: str, now: datetime, details=False
) -> dict:
    region = DISCOVERY_REGIONS[region_id]
    water = latest_for_region(
        session, WaterObservation, region_id, WaterObservation.observed_at
    )
    rainfall = latest_for_region(
        session, RainfallObservation, region_id, RainfallObservation.window_end
    )
    from backend.repositories.environment import evidence_metadata
    return {
        "discoveryRegion": {"id": region_id, "name": region["name"], "code": region["code"]},
        "coverage": "individual_stations",
        "water": {**water_payload(water, now, details), "evidence": evidence_metadata(session, "water", water)},
        "rainfall": {**rain_payload(rainfall, now), "evidence": evidence_metadata(session, "rainfall", rainfall)},
        "change24h": recent_change(session, water, now),
    }


def observation_history(
    session: Session,
    region_id: str,
    start: datetime,
    end: datetime,
    interval: str,
    details: bool = True,
) -> dict:
    """Time buckets preserve station/datum boundaries. Never sum rolling rain totals."""
    from backend.repositories.environment import history_evidence_metadata

    def bucket(stamp):
        stamp = utc(stamp).replace(minute=0, second=0, microsecond=0)
        return stamp.replace(hour=0) if interval == "day" else stamp

    water_groups: dict[tuple, list] = {}
    water_rows = session.scalars(
        select(WaterObservation)
        .where(
            WaterObservation.region_id == region_id,
            WaterObservation.observed_at >= start,
            WaterObservation.observed_at < end,
        )
        .order_by(WaterObservation.observed_at, WaterObservation.id)
    ).all()
    water_evidence = history_evidence_metadata(session, "water", water_rows)
    for row in water_rows:
        evidence = water_evidence.get(row.id)
        key = (
            bucket(row.observed_at),
            row.station_id,
            json.dumps(row.gauge_zero, sort_keys=True),
            evidence["seriesId"] if evidence else None,
        )
        water_groups.setdefault(key, []).append(row)
    water = []
    for (stamp, station_id, datum, series_id), rows in water_groups.items():
        values = [row.level_cm for row in rows]
        water.append(
            {
                "bucketStart": iso(stamp),
                "station": {**station(rows[-1]), "waterBody": rows[-1].water_body},
                "seriesId": series_id or hashlib.sha256(
                    f"{station_id}:{datum}".encode()
                ).hexdigest()[:24],
                **({"gaugeZero": rows[-1].gauge_zero} if details else {}),
                "firstObservedAt": iso(rows[0].observed_at),
                "lastObservedAt": iso(rows[-1].observed_at),
                "firstCm": values[0],
                "lastCm": values[-1],
                "minCm": min(values),
                "maxCm": max(values),
                "observations": len(rows),
                "evidenceRefs": [ref for row in rows if (ref := water_evidence.get(row.id))],
            }
        )
    rain_groups = {}
    rain_rows = session.scalars(
        select(RainfallObservation)
        .where(
            RainfallObservation.region_id == region_id,
            RainfallObservation.window_end >= start,
            RainfallObservation.window_end < end,
        )
        .order_by(RainfallObservation.window_end, RainfallObservation.id)
    ).all()
    rain_evidence = history_evidence_metadata(session, "rainfall", rain_rows)
    for row in rain_rows:
        evidence = rain_evidence.get(row.id)
        rain_groups[(bucket(row.window_end), row.station_id, evidence["seriesId"] if evidence else None)] = row
    rainfall = [
        {
            "bucketStart": iso(stamp),
            "station": station(row),
            "rainfall24hMm": row.total_mm,
            "windowStart": iso(row.window_start),
            "windowEnd": iso(row.window_end),
            "seriesId": series_id,
            "evidenceRefs": [ref] if (ref := rain_evidence.get(row.id)) else [],
        }
        for (stamp, _, series_id), row in rain_groups.items()
    ]
    return {
        "discoveryRegionId": region_id,
        "start": iso(start),
        "end": iso(end),
        "interval": interval,
        "water": water,
        "rainfall": rainfall,
        "provenance": "observed",
    }
