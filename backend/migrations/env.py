import os

from alembic import context
from sqlalchemy import create_engine, pool

url = os.environ["DATABASE_URL"]
if context.is_offline_mode():
    raise RuntimeError("Droplet migrations require a live PostgreSQL connection")

with create_engine(url, poolclass=pool.NullPool).connect() as connection:
    if connection.dialect.name != "postgresql":
        raise RuntimeError("Droplet requires PostgreSQL with PostGIS")
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
