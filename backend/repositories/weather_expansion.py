"""Typed source points and region-independent gauge views for checkpoint 4."""
from datetime import timedelta
from sqlalchemy import func, select
from backend.models.environment import DischargeRevision, EvidenceRevision, ObservationSeries, SourceEntity, TemperatureRevision
from backend.services.environment_contracts import canonical, digest, finite

def record_scalar(session, family, row, run_id, now):
    source = 'dwd' if family == 'temperature' else 'pegelonline'
    entity_id = f"{source}:{row['station_id']}"
    value = finite(row['value'])
    if family == 'discharge' and value < 0:
        raise ValueError('negative_discharge')
    for key in ('station_id', 'station_name', 'source_url'):
        if not isinstance(row.get(key), str) or not row[key]:
            raise ValueError('missing_identity')
    for key in ('observed_at', 'received_at'):
        if row[key].tzinfo is None or row[key] > now + timedelta(minutes=5):
            raise ValueError('invalid_timestamp')
    if not -90 <= finite(row['latitude']) <= 90 or not -180 <= finite(row['longitude']) <= 180:
        raise ValueError('invalid_coordinates')
    evidence = row['_evidence']
    if evidence['quality'] not in ('unknown', 'provisional', 'validated') or len(canonical(evidence).encode()) > 65536:
        raise ValueError('invalid_source_evidence')
    if not session.get(SourceEntity, entity_id):
        session.add(SourceEntity(id=entity_id, source=source, provider_id=row['station_id'],
            kind='weather_station' if family == 'temperature' else 'gauge', name=row['station_name']))
        session.flush()
    configuration = {key: row[key] for key in ('latitude', 'longitude', 'station_name')}
    configuration.update(crs='EPSG:4326', heightM=2 if family == 'temperature' else None)
    product, parameter, unit, statistic = ('dwd.hourly_temperature', 'TT_TU', '°C', 'hourly_value') if family == 'temperature' else ('pegelonline.q', 'Q', 'm³/s', 'instant')
    series_values = dict(entity_id=entity_id, product=product, parameter=parameter, unit=unit, statistic=statistic, configuration=configuration)
    series_id = digest(series_values)
    if not session.get(ObservationSeries, series_id):
        session.add(ObservationSeries(id=series_id, **series_values)); session.flush()
    evidence_id = digest([series_id, row['observed_at']])
    content_hash = digest([value, evidence['quality'], evidence['flags'], row['source_url']])
    previous = session.scalars(select(EvidenceRevision).where(EvidenceRevision.evidence_id == evidence_id)
        .order_by(EvidenceRevision.revision_number.desc()).limit(1)).first()
    if previous and previous.content_hash == content_hash:
        return previous
    number = previous.revision_number + 1 if previous else 1
    revision = EvidenceRevision(id=digest([evidence_id, number, content_hash]), evidence_id=evidence_id,
        series_id=series_id, supersedes=previous.id if previous else None, revision_number=number,
        kind='observation', quality=evidence['quality'], source_flags=evidence['flags'], source_url=row['source_url'],
        received_at=row['received_at'], normalization_version='weather/1', run_id=run_id, release_id=None,
        content_hash=content_hash, original=evidence['original'], original_hash=digest(evidence['original']), audit_basis=evidence['basis'])
    session.add(revision); session.flush()
    typed = TemperatureRevision(revision_id=revision.id, observed_at=row['observed_at'], temperature_c=value,
        height_m=2, statistic='hourly_value') if family == 'temperature' else DischargeRevision(
            revision_id=revision.id, observed_at=row['observed_at'], discharge_m3_s=value)
    session.add(typed); session.flush()
    return revision


def latest_points(session, model, product, entity_id=None):
    # First discard superseded revisions, then choose the latest observed instant per entity.
    observed = model.window_end if product == 'dwd.hourly_precipitation' else model.observed_at
    ranked = select(EvidenceRevision.id.label('id'), func.row_number().over(
        partition_by=ObservationSeries.entity_id,
        order_by=(observed.desc(), EvidenceRevision.received_at.desc(), EvidenceRevision.revision_number.desc())
    ).label('rank')).join(ObservationSeries, EvidenceRevision.series_id == ObservationSeries.id).join(
        model, model.revision_id == EvidenceRevision.id).where(ObservationSeries.product == product)
    if entity_id:
        ranked = ranked.where(ObservationSeries.entity_id == entity_id)
    ranked = ranked.subquery()
    return session.execute(select(model, EvidenceRevision, ObservationSeries).join(EvidenceRevision, model.revision_id == EvidenceRevision.id)
        .join(ObservationSeries, EvidenceRevision.series_id == ObservationSeries.id).join(ranked, ranked.c.id == EvidenceRevision.id)
        .where(ranked.c.rank == 1)).all()
