"""Rollback checkpoint 4 readers without deleting any evidence or user data.

Stop API/worker/beat and back up first. Extra tables and records remain available
for re-upgrade; checkpoint 3 readers ignore them. Only marker 004 is removed.
"""
from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from backend.models.water_migrations import WEATHER_VERSION, versions
from backend.repositories.environment import rotate_cache_namespace


def rollback_weather(engine):
    with engine.begin() as connection:
        if engine.dialect.name == 'postgresql':
            connection.execute(text('SELECT pg_advisory_xact_lock(7342060916)'))
            connection.execute(text('SELECT pg_advisory_xact_lock(7342060917)'))
        with Session(bind=connection) as session:
            rotate_cache_namespace(session)
            session.flush()
        connection.execute(delete(versions).where(versions.c.version == WEATHER_VERSION))


if __name__ == '__main__':
    import argparse
    import os
    from sqlalchemy import create_engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-rollback-weather', action='store_true', required=True)
    parser.parse_args()
    rollback_weather(create_engine(os.environ['DATABASE_URL']))
