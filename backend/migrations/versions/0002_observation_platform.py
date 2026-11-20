"""Create and populate the normalized observation store."""

from alembic import op
from sqlalchemy import text
import json

from backend.platform.catalog import METRICS, SOURCES

revision = "0002_observation_platform"
down_revision = "0001_measured_baseline"

DDL = (
    """CREATE TABLE data_sources (
        id text PRIMARY KEY, name text NOT NULL, url text NOT NULL, license text NOT NULL,
        license_url text NOT NULL, attribution text NOT NULL, datasets jsonb NOT NULL
    )""",
    """CREATE TABLE metrics (
        id text PRIMARY KEY, name text NOT NULL, unit text NOT NULL,
        description text NOT NULL, aggregation text NOT NULL
    )""",
    """CREATE TABLE monitoring_stations (
        id text PRIMARY KEY, source_id text NOT NULL REFERENCES data_sources(id),
        provider_id text NOT NULL, name text NOT NULL, geom geography(Point,4326),
        active boolean NOT NULL DEFAULT true, metadata jsonb NOT NULL DEFAULT '{}',
        seen_at timestamptz NOT NULL, UNIQUE(source_id, provider_id)
    )""",
    "CREATE INDEX monitoring_stations_geographic ON monitoring_stations USING gist(geom)",
    """CREATE TABLE station_metrics (
        station_id text NOT NULL REFERENCES monitoring_stations(id),
        metric_id text NOT NULL REFERENCES metrics(id), dataset text NOT NULL,
        PRIMARY KEY(station_id, metric_id)
    )""",
    """CREATE TABLE observations (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        station_id text NOT NULL, metric_id text NOT NULL,
        start_at timestamptz NOT NULL, end_at timestamptz NOT NULL,
        resolution text NOT NULL, value double precision,
        quality text NOT NULL CHECK (quality IN ('unknown','provisional','validated','withdrawn')),
        source_url text NOT NULL, ingested_at timestamptz NOT NULL,
        metadata jsonb NOT NULL, source_flags jsonb NOT NULL, content_hash text NOT NULL,
        original_value double precision, original_unit text, provider_revision text,
        revision integer NOT NULL DEFAULT 1,
        FOREIGN KEY(station_id, metric_id) REFERENCES station_metrics(station_id, metric_id),
        CHECK (start_at <= end_at),
        CHECK (value IS NULL OR (value > '-Infinity'::float8 AND value < 'Infinity'::float8)),
        CHECK ((quality = 'withdrawn') = (value IS NULL)),
        UNIQUE(station_id, metric_id, resolution, start_at, end_at)
    )""",
    "CREATE INDEX observations_station_time ON observations(station_id, metric_id, end_at DESC, id DESC)",
    "CREATE INDEX observations_metric_time ON observations(metric_id, end_at DESC, id DESC)",
    """CREATE TABLE observation_revisions (
        observation_id bigint NOT NULL REFERENCES observations(id), revision integer NOT NULL,
        snapshot jsonb NOT NULL, PRIMARY KEY(observation_id, revision)
    )""",
    """CREATE FUNCTION archive_observation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO observation_revisions VALUES (OLD.id, OLD.revision, to_jsonb(OLD));
            NEW.revision := OLD.revision + 1;
            RETURN NEW;
        END
    $$""",
    """CREATE TRIGGER observations_revision BEFORE UPDATE ON observations
        FOR EACH ROW EXECUTE FUNCTION archive_observation()""",
    """CREATE TABLE source_runs (
        id uuid PRIMARY KEY, source_id text NOT NULL REFERENCES data_sources(id),
        mode text NOT NULL, start_at timestamptz NOT NULL, end_at timestamptz NOT NULL,
        started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
        status text NOT NULL, summary jsonb NOT NULL DEFAULT '{}'
    )""",
    """CREATE TABLE synchronization_windows (
        station_id text NOT NULL REFERENCES monitoring_stations(id), dataset text NOT NULL,
        start_at timestamptz NOT NULL, end_at timestamptz NOT NULL,
        attempted_at timestamptz NOT NULL DEFAULT now(), succeeded_at timestamptz,
        status text NOT NULL, rows integer NOT NULL, attempts integer NOT NULL DEFAULT 1, detail text,
        PRIMARY KEY(station_id, dataset, start_at, end_at),
        CHECK (start_at < end_at)
    )""",
    """CREATE INDEX synchronization_latest ON synchronization_windows
        (station_id, dataset, end_at DESC) WHERE succeeded_at IS NOT NULL""",
)


def upgrade():
    for statement in DDL:
        op.execute(statement)
    connection = op.get_bind()
    for key, source in SOURCES.items():
        connection.execute(text("""INSERT INTO data_sources VALUES
            (:id,:name,:url,:license,:license_url,:attribution,CAST(:datasets AS jsonb))"""),
            dict(source, id=key, datasets=json.dumps(source["datasets"])))
    for key, (name, unit, description, aggregation) in METRICS.items():
        connection.execute(text("INSERT INTO metrics VALUES (:id,:name,:unit,:description,:aggregation)"),
                           dict(id=key, name=name, unit=unit, description=description, aggregation=aggregation))
    op.execute("""
        INSERT INTO monitoring_stations
        SELECT id, source, split_part(id, ':', 2), name, geom::geography, active,
               metadata || jsonb_build_object('river', river), checked_at
        FROM discovery_stations WHERE source IN ('dwd','pegelonline','uba')
    """)
    op.execute("""
        INSERT INTO monitoring_stations
        SELECT DISTINCT ON (e.id) e.id,e.source,e.provider_id,e.name,
            CASE WHEN s.configuration->>'latitude' IS NOT NULL AND s.configuration->>'longitude' IS NOT NULL
              THEN ST_SetSRID(ST_MakePoint((s.configuration->>'longitude')::float8,
                  (s.configuration->>'latitude')::float8),4326)::geography END,
            false, s.configuration::jsonb, now()
        FROM environment_source_entities e JOIN environment_series s ON s.entity_id=e.id
        WHERE e.source IN ('dwd','pegelonline','uba')
        ORDER BY e.id,s.id ON CONFLICT (id) DO NOTHING
    """)
    op.execute("""
        INSERT INTO station_metrics
        SELECT DISTINCT station.id, map.metric, map.dataset
        FROM discovery_stations station
        CROSS JOIN LATERAL jsonb_array_elements_text(station.products) product
        JOIN (VALUES ('water','water_level','pegelonline.w'), ('discharge','discharge','pegelonline.q'),
            ('rainfall','precipitation','dwd.hourly_precipitation'), ('temperature','temperature','dwd.hourly_temperature'),
            ('air','pm25','uba.airquality.v4'), ('air','pm10','uba.airquality.v4'),
            ('air','no2','uba.airquality.v4'), ('air','o3','uba.airquality.v4')) map(topic,metric,dataset)
          ON product=map.topic
        JOIN monitoring_stations s ON s.id=station.id
        ON CONFLICT DO NOTHING
    """)
    op.execute("""
        CREATE TEMP TABLE normalized_import ON COMMIT DROP AS
        SELECT s.entity_id station_id, s.product dataset, v.metric, v.start_at,v.end_at,v.resolution,v.value,
            r.quality,r.source_url,r.received_at,
            s.configuration::jsonb || v.metadata || jsonb_build_object(
              'legacySeriesId', s.id, 'legacyEvidenceId', r.evidence_id,
              'normalizationVersion', r.normalization_version, 'originalHash', r.original_hash,
              'legacySupersedes',r.supersedes) metadata,
            r.source_flags::jsonb source_flags,r.content_hash,r.id provider_revision,
            row_number() OVER (
                PARTITION BY s.entity_id,v.metric,v.resolution,v.start_at,v.end_at
                ORDER BY r.received_at,r.revision_number,r.id
            ) rank
        FROM environment_evidence_revisions r JOIN environment_series s ON s.id=r.series_id
        JOIN monitoring_stations st ON st.id=s.entity_id
        JOIN LATERAL (
            SELECT 'water_level' metric,observed_at start_at,observed_at end_at,'instant' resolution,
                level_cm value,jsonb_build_object('gaugeZero',gauge_zero,'references',reference_values,'condition',condition) metadata
            FROM (SELECT g.*, g."references" reference_values FROM environment_gauge_revisions g) g WHERE revision_id=r.id
            UNION ALL SELECT 'precipitation',window_start,window_end,'rolling_24h',total_mm,
                jsonb_build_object('hoursCovered',hours_covered) FROM environment_rain_revisions WHERE revision_id=r.id
            UNION ALL SELECT 'temperature',observed_at,observed_at,'hourly',temperature_c,'{}'::jsonb
                FROM environment_temperature_revisions WHERE revision_id=r.id
            UNION ALL SELECT 'discharge',observed_at,observed_at,'instant',discharge_m3_s,'{}'::jsonb
                FROM environment_discharge_revisions WHERE revision_id=r.id
            UNION ALL SELECT CASE pollutant WHEN 'PM2.5' THEN 'pm25' ELSE lower(pollutant) END,
                window_start,window_end,'hourly',concentration_ug_m3,jsonb_build_object('averagingSeconds',averaging_seconds)
                FROM environment_air_revisions WHERE revision_id=r.id
        ) v ON true
        JOIN metrics m ON m.id=v.metric
        WHERE r.kind='observation' AND r.quality<>'rejected'
            AND v.value > '-Infinity'::float8 AND v.value < 'Infinity'::float8
    """)
    op.execute("""
        INSERT INTO station_metrics SELECT DISTINCT station_id,metric,dataset FROM normalized_import
        ON CONFLICT DO NOTHING
    """)
    op.execute("""
        INSERT INTO observations(station_id,metric_id,start_at,end_at,resolution,value,quality,
            source_url,ingested_at,metadata,source_flags,content_hash,provider_revision,revision)
        SELECT DISTINCT ON (station_id,metric,resolution,start_at,end_at)
            station_id,metric,start_at,end_at,resolution,value,quality,source_url,received_at,
            metadata,source_flags,content_hash,provider_revision,rank
        FROM normalized_import ORDER BY station_id,metric,resolution,start_at,end_at,rank DESC
    """)
    op.execute("""
        INSERT INTO observation_revisions
        SELECT o.id,i.rank,to_jsonb(i) FROM normalized_import i JOIN observations o
          ON (o.station_id,o.metric_id,o.resolution,o.start_at,o.end_at)=(i.station_id,i.metric,i.resolution,i.start_at,i.end_at)
        WHERE i.rank<o.revision
    """)


def downgrade():
    raise RuntimeError("Follow the backup and application rollback procedure")
