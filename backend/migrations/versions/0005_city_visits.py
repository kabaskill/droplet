"""Anonymous daily municipality visit totals for adaptive cache warming."""
from alembic import op

revision = "0005_city_visits"
down_revision = "0004_city_cache"


def upgrade():
    op.execute("""
        CREATE TABLE city_visit_days (
            day date NOT NULL,
            ags text NOT NULL,
            visits bigint NOT NULL CHECK (visits > 0),
            PRIMARY KEY(day, ags)
        )
    """)


def downgrade():
    op.drop_table("city_visit_days")
