"""Add rate_cards.version, api_keys, and notification_preferences with PostgreSQL RLS.

Revision ID: 20261215_0009
Revises: 20261215_0008
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "20261215_0009"
down_revision = "20261215_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    rc_cols = {col["name"] for col in inspector.get_columns("rate_cards")}
    if "version" not in rc_cols:
        op.add_column("rate_cards", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))

    if "api_keys" not in tables:
        op.create_table(
            "api_keys",
            sa.Column("id", sa.String(length=40), primary_key=True),
            sa.Column("org_id", sa.String(length=40), sa.ForeignKey("organizations.id"), nullable=False, index=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("key_prefix", sa.String(length=20), nullable=False),
            sa.Column("key_hash", sa.String(length=128), nullable=False),
            sa.Column("created_by", sa.String(length=40), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        if bind.dialect.name == "postgresql":
            op.execute('ALTER TABLE "api_keys" ENABLE ROW LEVEL SECURITY')
            op.execute('ALTER TABLE "api_keys" FORCE ROW LEVEL SECURITY')
            op.execute(
                '''CREATE POLICY tenant_isolation ON "api_keys"
                USING (org_id = NULLIF(current_setting('app.current_org_id', true), ''))
                WITH CHECK (org_id = NULLIF(current_setting('app.current_org_id', true), ''))'''
            )

    if "notification_preferences" not in tables:
        op.create_table(
            "notification_preferences",
            sa.Column("id", sa.String(length=40), primary_key=True),
            sa.Column("org_id", sa.String(length=40), sa.ForeignKey("organizations.id"), nullable=False, index=True),
            sa.Column("user_id", sa.String(length=40), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("email_delays", sa.Boolean(), nullable=False, server_default="true"),
            sa.Column("email_failed_imports", sa.Boolean(), nullable=False, server_default="true"),
            sa.Column("email_deadlines", sa.Boolean(), nullable=False, server_default="true"),
            sa.Column("email_reports", sa.Boolean(), nullable=False, server_default="true"),
            sa.UniqueConstraint("org_id", "user_id"),
        )
        if bind.dialect.name == "postgresql":
            op.execute('ALTER TABLE "notification_preferences" ENABLE ROW LEVEL SECURITY')
            op.execute('ALTER TABLE "notification_preferences" FORCE ROW LEVEL SECURITY')
            op.execute(
                '''CREATE POLICY tenant_isolation ON "notification_preferences"
                USING (org_id = NULLIF(current_setting('app.current_org_id', true), ''))
                WITH CHECK (org_id = NULLIF(current_setting('app.current_org_id', true), ''))'''
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())
    if "notification_preferences" in tables:
        op.drop_table("notification_preferences")
    if "api_keys" in tables:
        op.drop_table("api_keys")
    rc_cols = {col["name"] for col in inspector.get_columns("rate_cards")}
    if "version" in rc_cols:
        op.drop_column("rate_cards", "version")
