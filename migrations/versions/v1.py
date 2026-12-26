from alembic import op
from pathlib import Path

revision = "001"
down_revision = None


def upgrade():
    op.get_bind().exec_driver_sql(Path("migrations/001.sql").read_text())


def downgrade():
    raise RuntimeError("Restore the pre-upgrade dump into a separate database")
