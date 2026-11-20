"""Track explicit backfill coverage separately from incremental checks."""

from alembic import op

revision = "0003_backfill_windows"
down_revision = "0002_observation_platform"


def upgrade():
    op.execute("ALTER TABLE synchronization_windows ADD COLUMN backfill boolean NOT NULL DEFAULT false")


def downgrade():
    raise RuntimeError("Follow the backup and application rollback procedure")
