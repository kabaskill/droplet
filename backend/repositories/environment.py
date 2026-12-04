"""Transactional evidence revisions, versioned associations and release promotion."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, text, update

from backend.models.environment import (
    DatasetRelease, EnvironmentVersion, EvidenceRevision, GaugeRevision,
    ObservationLink, ObservationSeries, Place, PlaceAlias, PlaceAssociation,
    RainRevision, SourceEntity,
)
from backend.services.environment_contracts import PRODUCTS, NORMALIZATION_VERSION, canonical, digest


def write_lock(session):
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(7342060917)"))


def generation(session):
    row = session.get(EnvironmentVersion, "views", populate_existing=True)
    return [row.namespace, row.generation]


def invalidate(session, families=None):
    ids = ["views", "metadata"] if families is None else ["views", *families]
    session.execute(update(EnvironmentVersion).where(EnvironmentVersion.id.in_(ids)).values(
        generation=EnvironmentVersion.generation + 1))


def seed_cache_scopes(session):
    for key in ('metadata', *PRODUCTS):
        if not session.get(EnvironmentVersion, key):
            session.add(EnvironmentVersion(id=key, generation=1, namespace=uuid4().hex))
    session.flush()


def cache_generation(session, identity):
    version = generation(session)
    if identity[0] == "city":
        # Include membership as well as revisions: removing/moving a station must
        # invalidate even when the remaining stations happen to have the same sum.
        nearby = session.scalar(text("""
            SELECT md5(coalesce(string_agg(s.id || ':' || s.observation_generation::text,
                                          ',' ORDER BY s.id),''))
            FROM discovery_locations p JOIN discovery_stations s
                ON ST_DWithin(s.geom::geography,p.geom::geography,150000)
            WHERE p.id=:place AND s.active
        """), {"place": identity[2]})
        return [*version, nearby]
    namespace = version[0]
    kind = identity[0]
    families = [] if kind == 'metadata' else ['water'] if kind in {'gauges', 'gauge', 'gauge-history'} else list(PRODUCTS)
    rows = session.scalars(select(EnvironmentVersion).where(EnvironmentVersion.id.in_(['metadata', *families]))
                          .execution_options(populate_existing=True)).all()
    return [namespace, sorted([[row.id, row.generation] for row in rows])]


def rotate_cache_namespace(session):
    """Run after restoring a backup so old Redis keys can never match the clone."""
    write_lock(session)
    session.execute(update(EnvironmentVersion).where(EnvironmentVersion.id == "views").values(
        namespace=uuid4().hex, generation=EnvironmentVersion.generation + 1))


def seed_places(session, now):
    from backend.domain.regions import STATE_REGIONS
    from backend.services.water_catalog import TARGETS
    session.add(EnvironmentVersion(id="views", generation=1, namespace=uuid4().hex))
    for region in STATE_REGIONS:
        key = region["id"]
        target = TARGETS[key]
        session.add(Place(id=key, kind="discovery_area", name=region["name"],
                          admin_code=region["code"], latitude=target.latitude,
                          longitude=target.longitude, metadata_version="baseline/1"))
        session.flush()
        session.add(PlaceAlias(alias=key, place_id=key))
        for topic in PRODUCTS:
            set_association(session, key, topic, None, "unavailable", "reviewed_link" if topic == "water" else "representative_nearby",
                            "individual_station", now, reason="no_imported_evidence")
    session.flush()


def set_association(session, place_id, topic, entity_id, state, method, scope, now,
                    *, candidates=None, reason="source_match", evidence_ref=None, distance_km=None):
    write_lock(session)
    if state not in {"verified", "ambiguous", "unavailable", "retired"}:
        raise ValueError("invalid_association_state")
    if method not in {"reviewed_link", "official_identifier", "boundary_intersection", "representative_nearby"}:
        raise ValueError("invalid_association_method")
    if (state == "verified" and not entity_id) or (state != "verified" and entity_id):
        raise ValueError("association_requires_unambiguous_entity")
    candidates = candidates or []
    if state == "ambiguous" and len(candidates) < 2:
        raise ValueError("ambiguous_association_requires_candidates")
    current = session.scalars(select(PlaceAssociation).where(
        PlaceAssociation.place_id == place_id, PlaceAssociation.topic == topic,
        PlaceAssociation.valid_to.is_(None))).first()
    values = dict(place_id=place_id, topic=topic, entity_id=entity_id, state=state,
                  method=method, scope=scope, candidates=candidates, reason=reason,
                  evidence_ref=evidence_ref, distance_km=distance_km)
    if current and all(getattr(current, key) == value for key, value in values.items()):
        return current
    version = current.version + 1 if current else 1
    if current:
        current.valid_to = now
    row = PlaceAssociation(id=digest([place_id, topic, version]), version=version,
                           valid_from=now, valid_to=None, **values)
    session.add(row)
    session.flush()
    invalidate(session)
    return row


def record_revision(session, family, row, *, evidence=None, run_id=None, legacy=False, link_compatibility=True):
    evidence = evidence or {}
    source = "pegelonline" if family == "water" else "dwd"
    entity_id = f"{source}:{row.station_id}"
    if not session.get(SourceEntity, entity_id):
        session.add(SourceEntity(id=entity_id, source=source, provider_id=row.station_id,
                                 kind="gauge" if family == "water" else "weather_station", name=row.station_name))
        session.flush()
    configuration = dict(latitude=row.latitude, longitude=row.longitude, crs="EPSG:4326",
                         stationName=row.station_name)
    if family == "water":
        configuration.update(gaugeZero=row.gauge_zero, waterBody=row.water_body)
    else:
        configuration.update(windowHours=24)
    series_values = dict(entity_id=entity_id, product=PRODUCTS[family],
                         parameter="W" if family == "water" else "R1",
                         unit="cm" if family == "water" else "mm",
                         statistic="instant" if family == "water" else "rolling_sum_24h",
                         configuration=configuration)
    series_id = digest(series_values)
    if not session.get(ObservationSeries, series_id):
        session.add(ObservationSeries(id=series_id, **series_values))
        session.flush()
    if family == "water":
        typed = dict(observed_at=row.observed_at, level_cm=row.level_cm, condition=row.condition,
                     gauge_zero=row.gauge_zero, references=row.references)
        instant = row.observed_at
        model = GaugeRevision
    else:
        typed = dict(window_start=row.window_start, window_end=row.window_end,
                     total_mm=row.total_mm, hours_covered=24)
        instant = row.window_end
        model = RainRevision
    evidence_id = digest([series_id, instant])
    quality = evidence.get("quality", "unknown")
    flags = evidence.get("flags", {})
    content_hash = digest([typed, quality, flags, row.source_url])
    previous = session.scalars(select(EvidenceRevision).where(
        EvidenceRevision.evidence_id == evidence_id).order_by(EvidenceRevision.revision_number.desc()).limit(1)).first()
    if previous and previous.content_hash == content_hash:
        revision = previous
    else:
        number = previous.revision_number + 1 if previous else 1
        revision = EvidenceRevision(id=digest([evidence_id, number, content_hash]), evidence_id=evidence_id,
            series_id=series_id, supersedes=previous.id if previous else None, revision_number=number,
            kind="observation", quality=quality, source_flags=flags, source_url=row.source_url,
            received_at=row.received_at, normalization_version="legacy/1" if legacy else NORMALIZATION_VERSION,
            run_id=run_id, release_id=None, content_hash=content_hash, original=evidence.get("original"),
            original_hash=digest(evidence["original"]) if evidence.get("original") is not None else None,
            audit_basis="legacy_import" if legacy else evidence.get("basis", "normalized_only"))
        session.add(revision)
        session.flush()
        session.add(model(revision_id=revision.id, **typed))
    if not link_compatibility:
        session.flush()
        return revision
    link = session.get(ObservationLink, (family, row.id))
    if link:
        link.revision_id = revision.id
    else:
        session.add(ObservationLink(family=family, observation_id=row.id, revision_id=revision.id))
    session.flush()
    return revision


def associate_latest(session, region_id, family, row, now):
    if not row:
        return
    from backend.services.environmental_sources import _distance_km
    from backend.services.water_catalog import GAUGE_IDS, TARGETS
    source = "pegelonline" if family == "water" else "dwd"
    target = TARGETS[region_id]
    distance = _distance_km(target.latitude, target.longitude, row.latitude, row.longitude)
    verified = row.station_id == GAUGE_IDS.get(region_id) if family == "water" else distance <= 50
    set_association(session, region_id, family, f"{source}:{row.station_id}" if verified else None,
                    "verified" if verified else "unavailable",
                    "reviewed_link" if family == "water" else "representative_nearby",
                    "individual_station", now, reason="catalogue_match" if verified else "unverified_match",
                    distance_km=round(distance, 3), evidence_ref=row.source_url)


def evidence_metadata(session, family, row):
    link = session.get(ObservationLink, (family, row.id)) if row else None
    revision = session.get(EvidenceRevision, link.revision_id) if link else None
    if not revision:
        return None
    return revision_metadata(revision)


def revision_metadata(revision):
    return dict(evidenceId=revision.evidence_id, revisionId=revision.id, seriesId=revision.series_id,
                quality=revision.quality, revised=revision.supersedes is not None,
                normalizationVersion=revision.normalization_version, auditBasis=revision.audit_basis,
                originalHash=revision.original_hash)


def history_evidence_metadata(session, family, rows):
    """Batch references so a year of history does not issue queries per reading."""
    ids = [row.id for row in rows]
    result = {}
    for offset in range(0, len(ids), 1000):
        statement = select(ObservationLink.observation_id, EvidenceRevision).join(
            EvidenceRevision, ObservationLink.revision_id == EvidenceRevision.id).where(
            ObservationLink.family == family, ObservationLink.observation_id.in_(ids[offset:offset + 1000]))
        result.update({observation_id: revision_metadata(revision)
                       for observation_id, revision in session.execute(statement)})
    return result


def register_release(session, product, content_hash, schema_version, source_url, attribution,
                     now, provider_version=None, published_at=None):
    """Idempotent staged release. Source-specific validators must precede promotion."""
    write_lock(session)
    key = digest([product, content_hash, schema_version])
    row = session.get(DatasetRelease, key)
    if not row:
        row = DatasetRelease(id=key, product=product, content_hash=content_hash,
            schema_version=schema_version, source_url=source_url, attribution=attribution,
            provider_version=provider_version, published_at=published_at, imported_at=now, status="staged")
        session.add(row)
        session.flush()
    return row


def promote_release(session, release_id, validate):
    write_lock(session)
    release = session.get(DatasetRelease, release_id)
    if release is None:
        raise ValueError("unknown_release")
    if release.status == "active":
        return
    validate(release)  # failure leaves last active release untouched in this transaction
    session.execute(update(DatasetRelease).where(DatasetRelease.product == release.product,
        DatasetRelease.status == "active").values(status="superseded"))
    release.status = "active"
    session.flush()
    invalidate(session)


def expire_observation_raw(session, family, now, days=30):
    """Only compact raw records expire. Typed revisions, releases and metadata remain."""
    if days <= 0:
        raise ValueError("raw_retention_must_be_positive")
    products = [PRODUCTS[family], 'pegelonline.q'] if family == 'water' else [PRODUCTS[family]]
    series = select(ObservationSeries.id).where(ObservationSeries.product.in_(products))
    result = session.execute(update(EvidenceRevision).where(EvidenceRevision.series_id.in_(series),
        EvidenceRevision.received_at < now - timedelta(days=days), EvidenceRevision.original.is_not(None)
    ).values(original=None).execution_options(synchronize_session=False))
    return result.rowcount
