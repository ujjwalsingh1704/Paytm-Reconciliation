"""Add expiration timestamps to account action tokens.

Revision ID: 20261215_0003
Revises: 20261215_0002
"""
from alembic import op
from sqlalchemy import Column, DateTime, inspect

revision = "20261215_0003"
down_revision = "20261215_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("users")}
    if "verify_token_expires_at" not in columns:
        op.add_column("users", Column("verify_token_expires_at", DateTime(timezone=True), nullable=True))
    if "reset_token_expires_at" not in columns:
        op.add_column("users", Column("reset_token_expires_at", DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("users")}
    if "reset_token_expires_at" in columns:
        op.drop_column("users", "reset_token_expires_at")
    if "verify_token_expires_at" in columns:
        op.drop_column("users", "verify_token_expires_at")
