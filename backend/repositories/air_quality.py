"""Revisioned UBA concentrations and bounded, unblended hourly station views."""
from datetime import UTC, datetime, timedelta
from sqlalchemy import select, func
from backend.models.environment import AirRevision, EvidenceRevision, ObservationSeries, SourceEntity, IngestionRun
from backend.repositories.environment import revision_metadata
from backend.repositories.water import iso
from backend.services.environment_contracts import digest
from backend.services.air_quality import PRODUCT, COMPONENTS


def record_air(session, row, run_id, now):
    station = row["station"]
    entity_id = "uba:" + station["id"]
    if not session.get(SourceEntity, entity_id):
        session.add(SourceEntity(id=entity_id, source="uba", provider_id=station["id"],
            kind="air_station", name=station["name"]))
        session.flush()
    config = {key: station[key] for key in ("latitude", "longitude", "setting", "stationType", "name")}
    config.update(timezone="CET", apiVersion=4)
    values = dict(entity_id=entity_id, product=PRODUCT, parameter=row["pollutant"],
        unit="µg/m³", statistic="hourly_mean", configuration=config)
    series_id = digest(values)
    if not session.get(ObservationSeries, series_id):
        session.add(ObservationSeries(id=series_id, **values))
        session.flush()
    evidence_id = digest([series_id, row["start"], row["end"]])
    flags = dict(officialIndex=row["index"], componentIndex=row["componentIndex"],
        incomplete=row["incomplete"], assessmentVersion="uba-lqi/v4")
    content_hash = digest([row["value"], row["quality"], flags, row["original"]])
    previous = session.scalars(select(EvidenceRevision).where(EvidenceRevision.evidence_id == evidence_id)
        .order_by(EvidenceRevision.revision_number.desc()).limit(1)).first()
    if previous and previous.content_hash == content_hash:
        return previous
    number = previous.revision_number + 1 if previous else 1
    revision = EvidenceRevision(id=digest([evidence_id, number, content_hash]), evidence_id=evidence_id,
        series_id=series_id, supersedes=previous.id if previous else None, revision_number=number,
        kind="observation", quality=row["quality"], source_flags=flags, source_url=row["sourceUrl"],
        received_at=now, normalization_version="uba-air/1", run_id=run_id, release_id=None,
        content_hash=content_hash, original=row["original"], original_hash=digest(row["original"]),
        audit_basis="source_record")
    session.add(revision)
    session.flush()
    session.add(AirRevision(revision_id=revision.id, pollutant=row["pollutant"],
        concentration_ug_m3=row["value"], window_start=row["start"], window_end=row["end"],
        averaging_seconds=3600))
    session.flush()
    return revision


def points(session, station_id=None, now=None):
    # Limit all current map/detail reads to the recent 72h. Stored history is retained.
    now = now or datetime.now(UTC)
    ranked = select(EvidenceRevision.id.label("id"), func.row_number().over(
        partition_by=(ObservationSeries.entity_id, AirRevision.pollutant, AirRevision.window_end),
        order_by=(EvidenceRevision.received_at.desc(), EvidenceRevision.revision_number.desc())
    ).label("rank")).join(ObservationSeries, EvidenceRevision.series_id == ObservationSeries.id).join(
        AirRevision, AirRevision.revision_id == EvidenceRevision.id).where(
            ObservationSeries.product == PRODUCT, AirRevision.window_end >= now - timedelta(hours=72))
    if station_id:
        ranked = ranked.where(ObservationSeries.entity_id == station_id)
    ranked = ranked.subquery()
    records = session.execute(select(AirRevision, EvidenceRevision, ObservationSeries)
        .join(EvidenceRevision, AirRevision.revision_id == EvidenceRevision.id)
        .join(ObservationSeries, EvidenceRevision.series_id == ObservationSeries.id)
        .join(ranked, ranked.c.id == EvidenceRevision.id).where(ranked.c.rank == 1)
        .order_by(AirRevision.window_end.desc())).all()
    # A correction can withdraw a component. The newest full source-hour record
    # determines presence; an older revision must not resurrect the removed value.
    reports = {}
    for point, revision, series in records:
        key = (series.entity_id, point.window_end)
        prior = reports.get(key)
        if prior is None or (revision.received_at, revision.revision_number) > (prior.received_at, prior.revision_number):
            reports[key] = revision
    return [(p, r, s) for p, r, s in records
            if p.pollutant in {
                COMPONENTS.get(c[0]) for c in reports[(s.entity_id, p.window_end)].original["values"][3:]
                if isinstance(c, list) and len(c) >= 3 and isinstance(c[1], (int, float))
                and not isinstance(c[1], bool) and c[1] >= 0
            }]



def air_readings(session, now=None):
    grouped = {}
    for point, revision, series in points(session, now=now):
        entry = grouped.setdefault(series.entity_id, dict(
            value=revision.source_flags["officialIndex"], unit="", observedAt=iso(point.window_end),
            windowStart=iso(point.window_start), condition=None, sourceUrl=revision.source_url,
            evidence=revision_metadata(revision), incomplete=revision.source_flags["incomplete"],
            pollutants={}, assessmentVersion="uba-lqi/v4"))
        # Per-pollutant latest values retain their OWN timestamps, never replace overall LQI.
        if point.pollutant not in entry["pollutants"]:
            entry["pollutants"][point.pollutant] = dict(value=point.concentration_ug_m3,
                unit="µg/m³", observedAt=iso(point.window_end), windowStart=iso(point.window_start),
                quality=revision.quality, index=revision.source_flags["componentIndex"])
    return grouped


def air_history(session, station_id, now=None):
    return [dict(pollutant=p.pollutant, value=p.concentration_ug_m3, unit="µg/m³",
        observedAt=iso(p.window_end), windowStart=iso(p.window_start),
        quality=r.quality, seriesId=s.id, revisionId=r.id)
        for p, r, s in points(session, station_id, now)]


def air_source_status(session):
    latest = session.scalars(select(IngestionRun).where(IngestionRun.product == PRODUCT)
        .order_by(IngestionRun.started_at.desc()).limit(1)).first()
    success = session.scalars(select(IngestionRun).where(
        IngestionRun.product == PRODUCT, IngestionRun.status.in_(["succeeded", "partial"]))
        .order_by(IngestionRun.finished_at.desc()).limit(1)).first()
    return dict(status=latest.status if latest else "not_imported",
        lastAttempt=iso(latest.started_at) if latest else None,
        lastSuccess=iso(success.finished_at) if success else None)
