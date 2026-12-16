"""Store encrypted provider connection credentials per workspace.

Revision ID: 20261215_0006
Revises: 20261215_0005
"""
from alembic import op
from sqlalchemy import Column, Text, String, inspect

revision = "20261215_0006"
down_revision = "20261215_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("data_sources")}
    if "credentials_ciphertext" not in columns:
        op.add_column("data_sources", Column("credentials_ciphertext", Text(), nullable=True))
    if "credentials_hint" not in columns:
        op.add_column("data_sources", Column("credentials_hint", String(32), nullable=False, server_default=""))


def downgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("data_sources")}
    if "credentials_hint" in columns:
        op.drop_column("data_sources", "credentials_hint")
    if "credentials_ciphertext" in columns:
        op.drop_column("data_sources", "credentials_ciphertext")
