"""Persist the user's source column mapping on import jobs.

Revision ID: 20261215_0004
Revises: 20261215_0003
"""
from alembic import op
from sqlalchemy import Column, Text, inspect

revision = "20261215_0004"
down_revision = "20261215_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("import_jobs")}
    if "mapping_json" not in columns:
        op.add_column("import_jobs", Column("mapping_json", Text(), nullable=False, server_default="{}"))


def downgrade() -> None:
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("import_jobs")}
    if "mapping_json" in columns:
        op.drop_column("import_jobs", "mapping_json")
