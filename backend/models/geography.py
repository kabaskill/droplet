"""PostGIS-only additive discovery schema; existing evidence/user tables are untouched."""

from sqlalchemy import text

DDL = [
    "CREATE EXTENSION IF NOT EXISTS postgis",
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    """CREATE TABLE IF NOT EXISTS discovery_releases (
        id text PRIMARY KEY, imported_at timestamptz NOT NULL DEFAULT now(), manifest jsonb NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS discovery_areas (
        id text PRIMARY KEY, name text NOT NULL, level text NOT NULL,
        geom geometry(MultiPolygon,4326) NOT NULL, release_id text NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS discovery_areas_geom ON discovery_areas USING gist(geom)",
    """CREATE TABLE IF NOT EXISTS discovery_locations (
        id text PRIMARY KEY, name text NOT NULL, aliases text NOT NULL, search_name text NOT NULL,
        municipality text NOT NULL, district text NOT NULL, state text NOT NULL, ags text NOT NULL,
        population integer NOT NULL DEFAULT 0, geom geometry(Point,4326) NOT NULL,
        release_id text NOT NULL, active boolean NOT NULL DEFAULT true)""",
    "CREATE INDEX IF NOT EXISTS discovery_locations_search ON discovery_locations USING gin(search_name gin_trgm_ops)",
    "CREATE INDEX IF NOT EXISTS discovery_locations_geom ON discovery_locations USING gist(geom)",
    """CREATE TABLE IF NOT EXISTS discovery_stations (
        id text PRIMARY KEY, name text NOT NULL, source text NOT NULL, river text,
        geom geometry(Point,4326) NOT NULL, products jsonb NOT NULL,
        checked_at timestamptz NOT NULL, active boolean NOT NULL DEFAULT true)""",
    "ALTER TABLE discovery_stations ADD COLUMN IF NOT EXISTS metadata jsonb NOT NULL DEFAULT '{}'::jsonb",
    "CREATE TABLE IF NOT EXISTS discovery_weather_checks (id text PRIMARY KEY, attempted_at timestamptz NOT NULL, status text NOT NULL)",
    "CREATE INDEX IF NOT EXISTS discovery_stations_distance ON discovery_stations USING gist((geom::geography))",
]


def migrate_geography(engine):
    if engine.dialect.name != "postgresql":
        return  # SQLite remains supported for the existing evidence unit tests only.
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(7342060916)"))
        for statement in DDL:
            conn.execute(text(statement))
