"""Explicit additive-schema rollback. Back up first; never run from app startup.

All environment tables and migration markers 003/004 are removed. Baseline measured
records, saved places, identity data and legacy tables are left intact. Preserve
the backup to retain the revision audit trail, which old code cannot read.
"""
from sqlalchemy import delete, text

from backend.models.environment import EnvironmentBase
from backend.models.water_migrations import ENVIRONMENT_VERSION, WEATHER_VERSION, versions


def rollback_foundation(engine):
    with engine.begin() as connection:
        if engine.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_xact_lock(7342060916)"))
            connection.execute(text("SELECT pg_advisory_xact_lock(7342060917)"))
        elif engine.dialect.name == "sqlite":
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        EnvironmentBase.metadata.drop_all(connection)
        connection.execute(delete(versions).where(versions.c.version.in_([ENVIRONMENT_VERSION, WEATHER_VERSION])))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-remove-foundation", action="store_true", required=True)
    parser.parse_args()
    # DATABASE_URL must be supplied explicitly; do not default to a database.
    import os
    from sqlalchemy import create_engine
    rollback_foundation(create_engine(os.environ["DATABASE_URL"]))
