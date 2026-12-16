"""Persist the file type for order, settlement, and bank imports.

Revision ID: 20261215_0005
Revises: 20261215_0004
"""
from alembic import op
from sqlalchemy import Column, String, inspect

revision = "20261215_0005"
down_revision = "20261215_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("import_jobs")}
    if "import_type" not in columns:
        op.add_column("import_jobs", Column("import_type", String(24), nullable=False, server_default="orders"))


def downgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("import_jobs")}
    if "import_type" in columns:
        op.drop_column("import_jobs", "import_type")
