from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import text

from backend.api.errors import ApiError, fail
from backend.models.database import session_scope
from backend.platform import queries

platform_router = APIRouter(
    prefix="/api/v1",
    tags=["Environmental data"],
    responses={
        422: {"model": ApiError, "description": "Invalid query parameters"},
        503: {"model": ApiError, "description": "Data temporarily unavailable"},
    },
)
NOT_FOUND = {404: {"model": ApiError, "description": "Station or metric not found"}}
Resolution = Literal["instant", "hourly", "rolling_24h"]
Quality = Literal["unknown", "provisional", "validated", "withdrawn"]


class Source(BaseModel):
    id: str
    name: str
    url: str
    license: str
    license_url: str
    attribution: str
    datasets: list[str]
    last_attempt: datetime | None
    last_success: datetime | None
    status: str


class Metric(BaseModel):
    id: str
    name: str
    unit: str
    description: str
    aggregation: str


class Station(BaseModel):
    id: str
    source_id: str
    provider_id: str
    name: str
    active: bool
    metrics: list[str]
    longitude: float | None
    latitude: float | None
    seen_at: datetime
    metadata: dict[str, Any]
    distance_km: float | None = None


class StationPage(BaseModel):
    items: list[Station]
    next_offset: int | None


class Observation(BaseModel):
    id: int
    station_id: str
    metric_id: str
    source_id: str
    resolution: Resolution
    start_at: datetime
    end_at: datetime
    value: float | None
    unit: str
    quality: Quality
    source_url: str
    ingested_at: datetime
    attribution: str
    source_flags: dict[str, Any]
    metadata: dict[str, Any]
    original_value: float | None
    original_unit: str | None
    content_hash: str
    provider_revision: str | None
    revision: int


class ObservationPage(BaseModel):
    items: list[Observation]
    next_cursor: str | None
    status: Literal["observed", "no_data"]


class TrendBucket(BaseModel):
    day: datetime
    gauge_zero: dict[str, Any] | None
    station_configuration: dict[str, Any] | None
    samples: int
    minimum: float
    maximum: float
    total: float | None
    all_validated: bool


class Trends(BaseModel):
    station_id: str
    metric_id: str
    resolution: Resolution
    unit: str
    timezone: Literal["UTC"] = "UTC"
    buckets: list[TrendBucket]
    status: Literal["observed", "no_data"]


class SeriesCoverage(BaseModel):
    metric_id: str
    resolution: Resolution
    first_observed: datetime
    last_observed: datetime
    last_ingested: datetime
    observations: int


class SyncWindow(BaseModel):
    dataset: str
    start_at: datetime
    end_at: datetime
    attempted_at: datetime
    succeeded_at: datetime | None
    status: Literal["observed", "partial", "no_data", "failed", "unavailable"]
    rows: int
    attempts: int
    detail: str | None


class Coverage(BaseModel):
    station_id: str
    series: list[SeriesCoverage]
    windows: list[SyncWindow]
    status: Literal["observed", "no_data"]
    next_offset: int | None


class AssessmentEvidence(BaseModel):
    observation_id: int
    revision: int
    observed_at: datetime
    quality: Quality


class AssessmentReading(BaseModel):
    id: int
    station_id: str
    metric_id: str
    resolution: Resolution
    start_at: datetime
    end_at: datetime
    value: float | None
    unit: str
    quality: Quality
    revision: int
    source_url: str


class AssessmentChange(BaseModel):
    direction: Literal["rising", "falling", "unchanged"]
    delta: float
    elapsed_hours: float
    evidence: list[AssessmentEvidence]


class SeasonalComparison(BaseModel):
    classification: Literal["below", "typical", "above"]
    lower: float
    median: float
    upper: float
    samples: int
    years: list[int]
    month: int
    evidence: list[AssessmentEvidence]


class AvailableRecord(BaseModel):
    kind: Literal["lowest", "highest"]
    start: datetime
    end: datetime
    days: int
    evidence: list[AssessmentEvidence]


class Assessment(BaseModel):
    interpretation_version: str
    evaluated_at: datetime
    valid_until: datetime
    availability: Literal["missing", "withdrawn", "future", "stale", "current"]
    current: AssessmentReading | None
    change: AssessmentChange | None
    week_change: AssessmentChange | None
    seasonal: SeasonalComparison | None
    record: AvailableRecord | None
    history_status: Literal["sufficient", "insufficient"]
    reference_years: int
    official_condition: Literal["low", "normal", "high"] | None


Identifier = Annotated[str, Query(min_length=1, max_length=160)]
Latitude = Annotated[float, Query(ge=-90, le=90)]
Longitude = Annotated[float, Query(ge=-180, le=180)]
Radius = Annotated[float, Query(gt=0, le=300)]
Offset = Annotated[int, Query(ge=0, le=10000)]
PageSize = Annotated[int, Query(ge=1, le=200)]


def geometry(lat, lon, radius):
    if any(value is None for value in (lat, lon, radius)) and any(value is not None for value in (lat, lon, radius)):
        fail(422, "invalid_coordinates", "latitude, longitude and radius_km must be supplied together")
    return queries.geo_parameters(lat, lon, radius)


def date_range(start, end, *, maximum=366, default=7):
    end = end or datetime.now(UTC)
    start = start or end - timedelta(days=default)
    if end <= start or end - start > timedelta(days=maximum):
        fail(422, "invalid_range", f"Supply an increasing range of at most {maximum} days")
    return start, end


def limit_execution(session):
    session.execute(text("SET LOCAL statement_timeout = '5s'"))


@platform_router.get("/sources", response_model=list[Source], operation_id="listSources")
def sources():
    with session_scope() as session:
        return queries.rows(session, """
            SELECT d.*,r.started_at last_attempt,good.finished_at last_success,
              coalesce(r.status,'not_imported') status
            FROM data_sources d
            LEFT JOIN LATERAL (SELECT started_at,status FROM source_runs
                WHERE source_id=d.id ORDER BY started_at DESC LIMIT 1) r ON true
            LEFT JOIN LATERAL (SELECT finished_at FROM source_runs
                WHERE source_id=d.id AND status IN ('succeeded','partial') AND coalesce(summary->>'rows','0')<>'0'
                ORDER BY finished_at DESC LIMIT 1) good ON true ORDER BY d.id
        """)


@platform_router.get("/metrics", response_model=list[Metric], operation_id="listMetrics")
def metrics():
    with session_scope() as session:
        return queries.rows(session, "SELECT * FROM metrics ORDER BY id")


@platform_router.get("/stations", response_model=StationPage, operation_id="listStations")
def stations(source: Identifier | None = None, metric: Identifier | None = None,
             active: bool | None = None, latitude: Latitude | None = None, longitude: Longitude | None = None,
             radius_km: Radius | None = None, limit: PageSize = 50, offset: Offset = 0):
    geo = geometry(latitude, longitude, radius_km)
    with session_scope() as session:
        limit_execution(session)
        items = queries.stations(session, source, metric, active, limit + 1, offset, **geo)
    return {"items": items[:limit], "next_offset": offset + limit if len(items) > limit and offset + limit <= 10000 else None}


@platform_router.get("/stations/{station_id}", response_model=Station, operation_id="getStation", responses=NOT_FOUND)
def station(station_id: str):
    with session_scope() as session:
        result = queries.station(session, station_id)
    if not result:
        fail(404, "unknown_station", "Station was not found")
    return result


@platform_router.get("/observations", response_model=ObservationPage, operation_id="listObservations", responses=NOT_FOUND)
def observations(station: Identifier | None = None, metric: Identifier | None = None, source: Identifier | None = None,
                 start: AwareDatetime | None = None, end: AwareDatetime | None = None, resolution: Resolution | None = None,
                 cursor: Annotated[str | None, Query(max_length=96)] = None,
                 order: Literal["desc", "asc"] = "desc", limit: PageSize = 100,
                 latitude: Latitude | None = None, longitude: Longitude | None = None, radius_km: Radius | None = None):
    geo = geometry(latitude, longitude, radius_km)
    start, end = date_range(start, end, maximum=366 if station else 31)
    position = None
    if cursor:
        try:
            stamp, row_id = cursor.rsplit("/", 1)
            stamp, row_id = datetime.fromisoformat(stamp), int(row_id)
            if stamp.tzinfo is None or not 0 < row_id < 2**63:
                raise ValueError
            position = stamp, row_id
        except ValueError:
            fail(422, "invalid_cursor", "Use a cursor returned by the observations endpoint")
    with session_scope() as session:
        limit_execution(session)
        if station and not queries.station(session, station):
            fail(404, "unknown_station", "Station was not found")
        items = queries.observations(session, dict(station=station, metric=metric, source=source, start=start,
                                                   end=end, resolution=resolution), limit + 1, position, order, **geo)
    next_cursor = f"{items[limit - 1]['end_at'].isoformat()}/{items[limit - 1]['id']}" if len(items) > limit else None
    page = items[:limit]
    return {"items": page, "next_cursor": next_cursor,
            "status": "observed" if any(item["value"] is not None for item in page) else "no_data"}


@platform_router.get("/trends", response_model=Trends, operation_id="getTrends", responses=NOT_FOUND)
def trends(station: Identifier, metric: Identifier, resolution: Resolution,
           start: AwareDatetime | None = None, end: AwareDatetime | None = None):
    start, end = date_range(start, end, default=30)
    with session_scope() as session:
        limit_execution(session)
        if not queries.station(session, station):
            fail(404, "unknown_station", "Station was not found")
        unit = session.scalar(text("SELECT unit FROM metrics WHERE id=:metric"), {"metric": metric})
        if unit is None:
            fail(404, "unknown_metric", "Metric was not found")
        buckets = queries.trends(session, dict(station=station, metric=metric, resolution=resolution, start=start, end=end))
    return dict(station_id=station, metric_id=metric, resolution=resolution, unit=unit,
                buckets=buckets, status="observed" if buckets else "no_data")


@platform_router.get("/coverage", response_model=Coverage, operation_id="getCoverage", responses=NOT_FOUND)
def coverage(station: Identifier, metric: Identifier | None = None, start: AwareDatetime | None = None,
             end: AwareDatetime | None = None, limit: PageSize = 50, offset: Offset = 0):
    start, end = date_range(start, end, maximum=3660, default=366)
    with session_scope() as session:
        limit_execution(session)
        if not queries.station(session, station):
            fail(404, "unknown_station", "Station was not found")
        series, windows = queries.coverage(session, station, metric, start, end, limit + 1, offset)
    return dict(station_id=station, series=series, windows=windows[:limit], status="observed" if series else "no_data",
                next_offset=offset + limit if len(windows) > limit and offset + limit <= 10000 else None)


@platform_router.get("/assessments", response_model=Assessment, operation_id="getAssessment", responses=NOT_FOUND)
def assessment(station: Identifier, metric: Identifier, resolution: Resolution):
    from backend.platform.assessments import TOPICS, read_assessment
    if metric not in TOPICS:
        fail(404, "unknown_metric", "Metric was not found")
    expected = "instant" if metric in {"water_level", "discharge"} else "hourly"
    if resolution != expected and not (metric == "precipitation" and resolution == "rolling_24h"):
        fail(422, "unsupported_resolution", "Use the metric's source observation resolution")
    with session_scope() as session:
        limit_execution(session)
        if not queries.station(session, station):
            fail(404, "unknown_station", "Station was not found")
        return read_assessment(session, station, metric, resolution)
