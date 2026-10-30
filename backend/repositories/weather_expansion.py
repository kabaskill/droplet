"""Typed source points and region-independent gauge views for checkpoint 4."""
from datetime import timedelta
from types import SimpleNamespace

from sqlalchemy import func, select

from backend.models.environment import (DischargeRevision, EvidenceRevision, GaugeCoverage,
    GaugeRevision, ObservationSeries, PlaceAssociation, SourceEntity, TemperatureRevision, ValidationIssue)
from backend.repositories.environment import record_revision, revision_metadata, set_association
from backend.repositories.water import freshness, iso, utc, water_payload
from backend.services.environment_contracts import canonical, digest, finite, validate_observation
from backend.services.water_catalog import TARGETS
from backend.services.environmental_sources import _distance_km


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


def persist_expansion(session, batch, family, now, run_id):
    counts = {'gauges': 0, 'discharge': 0, 'temperature': 0, 'rejected': 0}
    for topic in (('gauges', 'discharge') if family == 'water' else ('temperature',)):
        for row in batch.get(topic, []):
            try:
                if row.get('region_id') not in TARGETS:
                    raise ValueError('unknown_place')
                if topic == 'gauges':
                    validate_observation('water', row, now)
                    revision = record_revision(session, 'water', SimpleNamespace(**row), evidence=row['_evidence'],
                        run_id=run_id, link_compatibility=False)
                    entity_id = f"pegelonline:{row['station_id']}"
                    option = session.get(GaugeCoverage, (row['region_id'], entity_id))
                    if option is None:
                        option = GaugeCoverage(place_id=row['region_id'], entity_id=entity_id)
                        session.add(option)
                    target = TARGETS[row['region_id']]
                    option.distance_km = _distance_km(target.latitude, target.longitude, row['latitude'], row['longitude'])
                    option.verified_at = now
                else:
                    if topic == 'temperature':
                        target = TARGETS[row['region_id']]
                        distance = _distance_km(target.latitude, target.longitude, row['latitude'], row['longitude'])
                        if distance > 50:
                            raise ValueError('station_outside_radius')
                    revision = record_scalar(session, topic, row, run_id, now)
                    if topic == 'temperature':
                        set_association(session, row['region_id'], 'temperature', f"dwd:{row['station_id']}",
                            'verified', 'representative_nearby', 'individual_station', now,
                            distance_km=round(distance, 3), evidence_ref=row['source_url'])
                counts[topic] += 1
            except (ValueError, TypeError, KeyError, AttributeError) as error:
                counts['rejected'] += 1
                session.add(ValidationIssue(run_id=run_id, product='dwd.hourly_temperature' if topic == 'temperature' else 'pegelonline.q' if topic == 'discharge' else 'pegelonline.w',
                    place_id=row.get('region_id'), code=str(error)[:64], record_hash=digest(repr(row)), recorded_at=now))
    session.flush()
    return counts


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


def scalar_payload(session, family, entity_id, now):
    temp = family == 'temperature'
    rows = latest_points(session, TemperatureRevision if temp else DischargeRevision,
        'dwd.hourly_temperature' if temp else 'pegelonline.q', entity_id) if entity_id else []
    if not rows:
        return dict(status='unavailable', ageMinutes=None, value=None, observedAt=None, station=None, source=None, evidence=None)
    point, revision, series = rows[0]
    config = series.configuration
    return dict(**freshness(point.observed_at, now, 36 if temp else 2),
        value=point.temperature_c if temp else point.discharge_m3_s, observedAt=iso(point.observed_at),
        station=dict(id=entity_id.split(':', 1)[1], name=config['station_name'], latitude=config['latitude'], longitude=config['longitude']),
        source=dict(name='DWD CDC' if temp else 'PEGELONLINE', url=revision.source_url), evidence=revision_metadata(revision),
        heightM=2 if temp else None, statistic='hourly_value' if temp else 'instant')


def region_temperature(session, region_id, now):
    association = session.scalars(select(PlaceAssociation).where(PlaceAssociation.place_id == region_id,
        PlaceAssociation.topic == 'temperature', PlaceAssociation.valid_to.is_(None), PlaceAssociation.state == 'verified')).first()
    return scalar_payload(session, 'temperature', association.entity_id if association else None, now)


def gauge_payload(session, entity_id, now):
    rows = latest_points(session, GaugeRevision, 'pegelonline.w', entity_id)
    if not rows:
        return None
    point, revision, series = rows[0]
    config = series.configuration
    row = SimpleNamespace(station_id=entity_id.split(':', 1)[1], station_name=config['stationName'],
        latitude=config['latitude'], longitude=config['longitude'], water_body=config['waterBody'],
        level_cm=point.level_cm, observed_at=point.observed_at, gauge_zero=point.gauge_zero, references=point.references)
    row.condition = point.condition
    row.source_url = revision.source_url
    return {'water': {**water_payload(row, now, details=True), 'evidence': revision_metadata(revision)},
            'discharge': scalar_payload(session, 'discharge', entity_id, now)}


def gauge_options(session, region_id, now):
    result = []
    for option in session.scalars(select(GaugeCoverage).where(GaugeCoverage.place_id == region_id).order_by(GaugeCoverage.distance_km)):
        payload = gauge_payload(session, option.entity_id, now)
        if payload:
            result.append(dict(id=option.entity_id.split(':', 1)[1], name=payload['water']['station']['name'],
                waterBody=payload['water']['station']['waterBody'], distanceKm=round(option.distance_km, 1), scope='individual_station'))
    return result


def scalar_history(session, family, entity_id, start, end, interval):
    if not entity_id:
        return []
    model = TemperatureRevision if family == 'temperature' else DischargeRevision
    rows = session.execute(select(model, EvidenceRevision, ObservationSeries).join(EvidenceRevision, model.revision_id == EvidenceRevision.id)
        .join(ObservationSeries, EvidenceRevision.series_id == ObservationSeries.id).where(ObservationSeries.entity_id == entity_id,
            model.observed_at >= start, model.observed_at < end).order_by(model.observed_at, EvidenceRevision.revision_number)).all()
    buckets = {}
    for point, revision, series in rows:
        stamp = utc(point.observed_at).replace(minute=0, second=0, microsecond=0)
        if interval == 'day':
            stamp = stamp.replace(hour=0)
        buckets[(stamp, series.id)] = dict(bucketStart=iso(stamp), observedAt=iso(point.observed_at),
            value=point.temperature_c if family == 'temperature' else point.discharge_m3_s,
            seriesId=series.id, station=dict(id=entity_id.split(':', 1)[1], name=series.configuration['station_name']),
            evidenceRefs=[revision_metadata(revision)])
    return list(buckets.values())


def expanded_history(session, region_id, start, end, interval, details=True):
    from backend.repositories.water import observation_history, latest_for_region
    from backend.models.water import WaterObservation
    result = observation_history(session, region_id, start, end, interval, details)
    gauge = latest_for_region(session, WaterObservation, region_id, WaterObservation.observed_at)
    # Keep previously associated stations in history; series IDs prevent joining
    # incompatible station/configuration segments in the chart.
    entities = session.scalars(select(PlaceAssociation.entity_id).where(PlaceAssociation.place_id == region_id,
        PlaceAssociation.topic == 'temperature', PlaceAssociation.state == 'verified').distinct()).all()
    result['temperature'] = sorted((point for entity in entities
        for point in scalar_history(session, 'temperature', entity, start, end, interval)),
        key=lambda point: (point['observedAt'], point['seriesId']))
    result['discharge'] = scalar_history(session, 'discharge', f'pegelonline:{gauge.station_id}' if gauge else None, start, end, interval)
    return result


def gauge_history(session, entity_id, start, end, interval):
    rows = session.execute(select(GaugeRevision, EvidenceRevision, ObservationSeries).join(EvidenceRevision,
        GaugeRevision.revision_id == EvidenceRevision.id).join(ObservationSeries, EvidenceRevision.series_id == ObservationSeries.id)
        .where(ObservationSeries.entity_id == entity_id, GaugeRevision.observed_at >= start, GaugeRevision.observed_at < end)
        .order_by(GaugeRevision.observed_at, EvidenceRevision.revision_number)).all()
    current = {revision.evidence_id: (point, revision, series) for point, revision, series in rows}
    buckets = {}
    for point, revision, series in current.values():
        stamp = utc(point.observed_at).replace(minute=0, second=0, microsecond=0)
        if interval == 'day':
            stamp = stamp.replace(hour=0)
        buckets.setdefault((stamp, series.id), []).append((point, revision, series))
    water = []
    for (stamp, series_id), values in buckets.items():
        point, revision, series = values[-1]
        water.append(dict(bucketStart=iso(stamp), lastObservedAt=iso(point.observed_at), lastCm=point.level_cm,
            minCm=min(p.level_cm for p, _, _ in values), maxCm=max(p.level_cm for p, _, _ in values),
            seriesId=series_id, station=dict(id=entity_id.split(':', 1)[1], name=series.configuration['stationName']),
            evidenceRefs=[revision_metadata(r) for _, r, _ in values]))
    return dict(start=iso(start), end=iso(end), interval=interval, water=water, rainfall=[], temperature=[],
        discharge=scalar_history(session, 'discharge', entity_id, start, end, interval))
