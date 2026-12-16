"""Convert string date columns to native DATE columns and widen users.mfa_secret for encrypted storage.

Revision ID: 20261215_0007
Revises: 20261215_0006
"""
from alembic import op
import sqlalchemy as sa

revision = "20261215_0007"
down_revision = "20261215_0006"
branch_labels = None
depends_on = None

DATE_COLUMNS = (
    ("orders", "order_date"),
    ("batches", "batch_date"),
    ("batches", "due_date"),
    ("bank_transactions", "txn_date"),
    ("refunds", "refund_date"),
    ("recovery_cases", "deadline"),
    ("rate_cards", "effective_from"),
)


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "mfa_secret",
            existing_type=sa.String(length=80),
            type_=sa.Text(),
            existing_nullable=True,
        )

    for table, col in DATE_COLUMNS:
        with op.batch_alter_table(table) as batch_op:
            batch_op.alter_column(
                col,
                existing_type=sa.String(length=10),
                type_=sa.Date(),
                existing_nullable=False,
                postgresql_using=f"{col}::date" if is_pg else None,
            )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    for table, col in reversed(DATE_COLUMNS):
        with op.batch_alter_table(table) as batch_op:
            batch_op.alter_column(
                col,
                existing_type=sa.Date(),
                type_=sa.String(length=10),
                existing_nullable=False,
                postgresql_using=f"to_char({col}, 'YYYY-MM-DD')" if is_pg else None,
            )

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "mfa_secret",
            existing_type=sa.Text(),
            type_=sa.String(length=80),
            existing_nullable=True,
        )
