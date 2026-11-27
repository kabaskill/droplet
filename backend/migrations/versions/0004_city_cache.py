"""Track committed observation changes for the city snapshot cache."""
from alembic import op

revision = "0004_city_cache"
down_revision = "0003_backfill_windows"


def upgrade():
    op.execute("ALTER TABLE discovery_stations ADD COLUMN observation_generation bigint NOT NULL DEFAULT 0")


def downgrade():
    op.drop_column("discovery_stations", "observation_generation")
