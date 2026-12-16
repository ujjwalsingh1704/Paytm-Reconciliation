"""Add source_files.file_hash and versioned column_mappings table with PostgreSQL RLS.

Revision ID: 20261215_0008
Revises: 20261215_0007
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "20261215_0008"
down_revision = "20261215_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    source_cols = {col["name"] for col in inspector.get_columns("source_files")}
    if "file_hash" not in source_cols:
        op.add_column("source_files", sa.Column("file_hash", sa.String(length=64), nullable=False, server_default=""))
        op.create_index("ix_source_files_file_hash", "source_files", ["file_hash"])

    if "column_mappings" not in set(inspector.get_table_names()):
        op.create_table(
            "column_mappings",
            sa.Column("id", sa.String(length=40), primary_key=True),
            sa.Column("org_id", sa.String(length=40), sa.ForeignKey("organizations.id"), nullable=False, index=True),
            sa.Column("import_type", sa.String(length=24), nullable=False),
            sa.Column("provider_hint", sa.String(length=40), nullable=False, server_default="default"),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("mapping_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        if bind.dialect.name == "postgresql":
            op.execute('ALTER TABLE "column_mappings" ENABLE ROW LEVEL SECURITY')
            op.execute('ALTER TABLE "column_mappings" FORCE ROW LEVEL SECURITY')
            op.execute(
                '''CREATE POLICY tenant_isolation ON "column_mappings"
                USING (org_id = NULLIF(current_setting('app.current_org_id', true), ''))
                WITH CHECK (org_id = NULLIF(current_setting('app.current_org_id', true), ''))'''
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if "column_mappings" in set(inspector.get_table_names()):
        op.drop_table("column_mappings")
    source_cols = {col["name"] for col in inspector.get_columns("source_files")}
    if "file_hash" in source_cols:
        op.drop_index("ix_source_files_file_hash", table_name="source_files")
        op.drop_column("source_files", "file_hash")
