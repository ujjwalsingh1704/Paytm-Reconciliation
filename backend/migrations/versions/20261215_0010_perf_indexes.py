"""Add composite indexes for 100k+ record overview and reconciliation queries.

Revision ID: 20261215_0010
Revises: 20261215_0009
"""
from alembic import op
from sqlalchemy import inspect

revision = "20261215_0010"
down_revision = "20261215_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    def _ensure_index(name: str, table: str, cols: list[str]) -> None:
        existing = {idx["name"] for idx in inspector.get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, cols)

    _ensure_index("ix_orders_org_batch", "orders", ["org_id", "batch_id"])
    _ensure_index("ix_batches_org_date", "batches", ["org_id", "batch_date"])
    _ensure_index("ix_bank_org_batch", "bank_transactions", ["org_id", "batch_id"])


def downgrade() -> None:
    for name, table in (
        ("ix_bank_org_batch", "bank_transactions"),
        ("ix_batches_org_date", "batches"),
        ("ix_orders_org_batch", "orders"),
    ):
        op.drop_index(name, table_name=table)
