"""Adopt the existing measured-data, saved places and geographic schema."""

from alembic import op
from backend.models.geography import DDL
from backend.models.water_migrations import migrate_water_schema

revision = "0001_measured_baseline"
down_revision = None


def upgrade():
    connection = op.get_bind()
    # The pre-Alembic migration owns its transaction. Its version table makes
    # resuming safe if this process exits before Alembic records the revision.
    with op.get_context().autocommit_block():
        migrate_water_schema(connection.engine)
    for statement in DDL:
        op.execute(statement)
    op.execute("ALTER TABLE discovery_stations ADD COLUMN IF NOT EXISTS metadata jsonb NOT NULL DEFAULT '{}'::jsonb")


def downgrade():
    raise RuntimeError("Restore a verified backup to roll back the baseline")
