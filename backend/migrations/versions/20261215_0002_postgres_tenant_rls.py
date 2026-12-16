"""Enable database-enforced tenant isolation for PostgreSQL.

Revision ID: 20261215_0002
Revises: 20261215_0001
"""
from alembic import op
from sqlalchemy import inspect

from app.models import ReportSchedule

revision = "20261215_0002"
down_revision = "20261215_0001"
branch_labels = None
depends_on = None

TENANT_TABLES = (
    "data_sources",
    "source_files",
    "import_jobs",
    "orders",
    "batches",
    "bank_transactions",
    "refunds",
    "recovery_cases",
    "recovery_events",
    "rate_cards",
    "notifications",
    "audit_logs",
    "saved_filters",
    "data_gaps",
    "assistant_messages",
    "report_schedules",
)


def upgrade() -> None:
    bind = op.get_bind()
    ReportSchedule.__table__.create(bind=bind, checkfirst=True)
    if bind.dialect.name != "postgresql":
        return
    tables = set(inspect(bind).get_table_names())
    for table in TENANT_TABLES:
        if table not in tables:
            continue
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"')
        op.execute(
            f'''CREATE POLICY tenant_isolation ON "{table}"
            USING (org_id = NULLIF(current_setting('app.current_org_id', true), ''))
            WITH CHECK (org_id = NULLIF(current_setting('app.current_org_id', true), ''))'''
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    tables = set(inspect(bind).get_table_names())
    for table in TENANT_TABLES:
        if table not in tables:
            continue
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
