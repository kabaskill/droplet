"""Additive evidence foundation. Typed values stay in source-family tables."""
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class EnvironmentBase(DeclarativeBase):
    pass


class EnvironmentVersion(EnvironmentBase):
    __tablename__ = "environment_versions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    generation: Mapped[int] = mapped_column(Integer, default=1)
    namespace: Mapped[str] = mapped_column(String(64))


class Place(EnvironmentBase):
    __tablename__ = "environment_places"
    __table_args__ = (CheckConstraint("kind IN ('city', 'discovery_area')"),)
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(255))
    admin_code: Mapped[str | None] = mapped_column(String(64))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    metadata_version: Mapped[str] = mapped_column(String(64))


class PlaceAlias(EnvironmentBase):
    __tablename__ = "environment_place_aliases"
    alias: Mapped[str] = mapped_column(String(100), primary_key=True)
    place_id: Mapped[str] = mapped_column(ForeignKey(Place.id))


class SourceEntity(EnvironmentBase):
    __tablename__ = "environment_source_entities"
    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    source: Mapped[str] = mapped_column(String(64))
    provider_id: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(32))
    # Metadata is revisioned in series/evidence, never silently used for old rows.
    name: Mapped[str] = mapped_column(String(255))


class ObservationSeries(EnvironmentBase):
    __tablename__ = "environment_series"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entity_id: Mapped[str] = mapped_column(ForeignKey(SourceEntity.id))
    product: Mapped[str] = mapped_column(String(64))
    parameter: Mapped[str] = mapped_column(String(64))
    unit: Mapped[str] = mapped_column(String(32))
    statistic: Mapped[str] = mapped_column(String(32))
    configuration: Mapped[dict] = mapped_column(JSON)  # datum, geometry/CRS, method/model/depth


class PlaceAssociation(EnvironmentBase):
    __tablename__ = "environment_place_associations"
    __table_args__ = (CheckConstraint("state IN ('verified', 'ambiguous', 'unavailable', 'retired')"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    place_id: Mapped[str] = mapped_column(ForeignKey(Place.id), index=True)
    topic: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str | None] = mapped_column(ForeignKey(SourceEntity.id))
    state: Mapped[str] = mapped_column(String(20))
    method: Mapped[str] = mapped_column(String(40))
    scope: Mapped[str] = mapped_column(String(40))
    distance_km: Mapped[float | None] = mapped_column(Float)
    candidates: Mapped[list] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(String(100))
    evidence_ref: Mapped[str | None] = mapped_column(String(500))
    version: Mapped[int] = mapped_column(Integer)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IngestionRun(EnvironmentBase):
    __tablename__ = "environment_ingestion_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product: Mapped[str] = mapped_column(String(64), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32))
    accepted: Mapped[int] = mapped_column(Integer, default=0)
    rejected: Mapped[int] = mapped_column(Integer, default=0)
    failures: Mapped[dict] = mapped_column(JSON, default=dict)


class SourceCheck(EnvironmentBase):
    __tablename__ = "environment_source_checks"
    product: Mapped[str] = mapped_column(String(64), primary_key=True)
    place_id: Mapped[str] = mapped_column(ForeignKey(Place.id), primary_key=True)
    last_attempt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_success: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_failure: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32))
    run_id: Mapped[str] = mapped_column(ForeignKey(IngestionRun.id))


class DatasetRelease(EnvironmentBase):
    __tablename__ = "environment_dataset_releases"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product: Mapped[str] = mapped_column(String(64), index=True)
    provider_version: Mapped[str | None] = mapped_column(String(255))
    content_hash: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    schema_version: Mapped[str] = mapped_column(String(64))
    source_url: Mapped[str] = mapped_column(String(500))
    attribution: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24))  # staged/active/superseded/rejected


class EvidenceRevision(EnvironmentBase):
    __tablename__ = "environment_evidence_revisions"
    __table_args__ = (CheckConstraint("quality IN ('unknown', 'provisional', 'validated', 'rejected')"),
        CheckConstraint("kind IN ('observation', 'model', 'forecast', 'annual_assessment', 'reported_exceedance')"),
        CheckConstraint("revision_number > 0"))
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(String(64), index=True)
    series_id: Mapped[str] = mapped_column(ForeignKey(ObservationSeries.id))
    supersedes: Mapped[str | None] = mapped_column(ForeignKey("environment_evidence_revisions.id"))
    revision_number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(32))
    quality: Mapped[str] = mapped_column(String(24))
    source_flags: Mapped[dict] = mapped_column(JSON)
    source_url: Mapped[str] = mapped_column(String(500))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    normalization_version: Mapped[str] = mapped_column(String(64))
    run_id: Mapped[str | None] = mapped_column(ForeignKey(IngestionRun.id))
    release_id: Mapped[str | None] = mapped_column(ForeignKey(DatasetRelease.id))
    content_hash: Mapped[str] = mapped_column(String(64))
    original: Mapped[dict | None] = mapped_column(JSON)  # bounded source record, never invented
    original_hash: Mapped[str | None] = mapped_column(String(64))
    audit_basis: Mapped[str] = mapped_column(String(32))


class GaugeRevision(EnvironmentBase):
    __tablename__ = "environment_gauge_revisions"
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    level_cm: Mapped[float] = mapped_column(Float)
    condition: Mapped[str] = mapped_column(String(16))
    gauge_zero: Mapped[dict | None] = mapped_column(JSON)
    references: Mapped[list] = mapped_column(JSON)


class RainRevision(EnvironmentBase):
    __tablename__ = "environment_rain_revisions"
    __table_args__ = (CheckConstraint("total_mm >= 0"), CheckConstraint("window_end > window_start"))
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    total_mm: Mapped[float] = mapped_column(Float)
    hours_covered: Mapped[int] = mapped_column(Integer)


class ObservationLink(EnvironmentBase):
    """Compatibility row -> current immutable revision; saved places keep their IDs."""
    __tablename__ = "environment_observation_links"
    family: Mapped[str] = mapped_column(String(16), primary_key=True)
    observation_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id))


class ValidationIssue(EnvironmentBase):
    __tablename__ = "environment_validation_issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey(IngestionRun.id))
    product: Mapped[str] = mapped_column(String(64))
    place_id: Mapped[str | None] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(64))
    record_hash: Mapped[str] = mapped_column(String(64))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# Typed storage boundaries for later source slices. No rows are seeded or fetched.
# Series configuration carries station setting/method or model/grid/depth versions;
# release_id on the envelope pins annual/report data independently of observation TTL.
class AirRevision(EnvironmentBase):
    __tablename__ = "environment_air_revisions"
    __table_args__ = (CheckConstraint("window_end > window_start"), CheckConstraint("averaging_seconds > 0"))
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    pollutant: Mapped[str] = mapped_column(String(32))
    concentration_ug_m3: Mapped[float] = mapped_column(Float)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    averaging_seconds: Mapped[int] = mapped_column(Integer)


class SoilModelRevision(EnvironmentBase):
    __tablename__ = "environment_soil_model_revisions"
    __table_args__ = (CheckConstraint("depth_bottom_cm > depth_top_cm"),)
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    smi: Mapped[float] = mapped_column(Float)
    depth_top_cm: Mapped[float] = mapped_column(Float)
    depth_bottom_cm: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(100))
    reference_period: Mapped[str] = mapped_column(String(100))
    product_date: Mapped[str] = mapped_column(String(10))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BathingAssessmentRevision(EnvironmentBase):
    __tablename__ = "environment_bathing_assessment_revisions"
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    reporting_year: Mapped[int] = mapped_column(Integer)
    classification: Mapped[str | None] = mapped_column(String(64))
    missing_reason: Mapped[str | None] = mapped_column(String(255))
    assessment_basis: Mapped[str] = mapped_column(String(255))


class WaterQualityRevision(EnvironmentBase):
    __tablename__ = "environment_water_quality_revisions"
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    sample_date: Mapped[str] = mapped_column(String(10))
    parameter: Mapped[str] = mapped_column(String(100))
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(32))
    value_state: Mapped[str] = mapped_column(String(32))
    limit_operator: Mapped[str | None] = mapped_column(String(4))
    limit_value: Mapped[float | None] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(255))


class ExceedanceRevision(EnvironmentBase):
    __tablename__ = "environment_exceedance_revisions"
    __table_args__ = (CheckConstraint("analysis_count IS NULL OR analysis_count >= 0"),
                     CheckConstraint("exceedance_count >= 0"))
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    reporting_year: Mapped[int] = mapped_column(Integer)
    report_type: Mapped[str] = mapped_column(String(100))
    parameter: Mapped[str] = mapped_column(String(100))
    analysis_count: Mapped[int | None] = mapped_column(Integer)
    exceedance_count: Mapped[int] = mapped_column(Integer)
    municipality_codes: Mapped[list] = mapped_column(JSON)
    original_row: Mapped[str] = mapped_column(String(255))
    maximum: Mapped[float | None] = mapped_column(Float)
    median: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(32))
    denominator_scope: Mapped[str | None] = mapped_column(String(255))


class TemperatureRevision(EnvironmentBase):
    __tablename__ = "environment_temperature_revisions"
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    temperature_c: Mapped[float] = mapped_column(Float)
    height_m: Mapped[float] = mapped_column(Float)
    statistic: Mapped[str] = mapped_column(String(32))


class DischargeRevision(EnvironmentBase):
    __tablename__ = "environment_discharge_revisions"
    revision_id: Mapped[str] = mapped_column(ForeignKey(EvidenceRevision.id), primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    discharge_m3_s: Mapped[float] = mapped_column(Float)


class GaugeCoverage(EnvironmentBase):
    """Reviewed catalogue options; never a statewide water measurement."""
    __tablename__ = "environment_gauge_coverage"
    place_id: Mapped[str] = mapped_column(ForeignKey(Place.id), primary_key=True)
    entity_id: Mapped[str] = mapped_column(ForeignKey(SourceEntity.id), primary_key=True)
    distance_km: Mapped[float] = mapped_column(Float)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
