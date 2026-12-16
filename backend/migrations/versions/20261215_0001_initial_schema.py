"""Create the initial RupeeTrace schema for fresh databases.

Revision ID: 20261215_0001
Revises:
"""
from alembic import op

from app import models  # noqa: F401
from app.database import Base

revision = "20261215_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # checkfirst also lets existing installations adopt Alembic without rebuilding tables.
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    # The initial production data schema is intentionally not dropped automatically.
    pass
