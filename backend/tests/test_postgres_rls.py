import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.database import set_tenant_context
from app.models import BankTransaction, Batch, Organization

POSTGRES_URL = os.getenv("POSTGRES_RLS_TEST_URL")
pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="PostgreSQL RLS integration URL is not configured")


def test_database_policies_isolate_tenant_reads_and_writes():
    admin_url = os.environ["MIGRATION_DATABASE_URL"]
    admin_engine = create_engine(admin_url)
    app_engine = create_engine(POSTGRES_URL)
    org_a = f"org_rls_a_{uuid4().hex[:8]}"
    org_b = f"org_rls_b_{uuid4().hex[:8]}"
    batch_a = f"bat_rls_a_{uuid4().hex[:8]}"
    batch_b = f"bat_rls_b_{uuid4().hex[:8]}"
    try:
        with Session(admin_engine) as admin:
            admin.add_all([
                Organization(id=org_a, name="RLS tenant A"),
                Organization(id=org_b, name="RLS tenant B"),
                Batch(id=batch_a, org_id=org_a, batch_code=batch_a, flow="prepaid", provider="test", batch_date="2026-01-01", due_date="2026-01-03"),
                Batch(id=batch_b, org_id=org_b, batch_code=batch_b, flow="prepaid", provider="test", batch_date="2026-01-01", due_date="2026-01-03"),
            ])
            admin.commit()

        with Session(app_engine) as app_db:
            set_tenant_context(app_db, org_a)
            visible = app_db.query(Batch).all()
            assert [item.id for item in visible] == [batch_a]

        with Session(app_engine) as app_db:
            set_tenant_context(app_db, org_a)
            app_db.add(BankTransaction(org_id=org_b, txn_date="2026-01-01", amount_paise=100, utr="foreign"))
            with pytest.raises(DBAPIError):
                app_db.flush()
            app_db.rollback()
    finally:
        with Session(admin_engine) as admin:
            admin.query(BankTransaction).filter(BankTransaction.org_id.in_([org_a, org_b])).delete(synchronize_session=False)
            admin.query(Batch).filter(Batch.org_id.in_([org_a, org_b])).delete(synchronize_session=False)
            admin.query(Organization).filter(Organization.id.in_([org_a, org_b])).delete(synchronize_session=False)
            admin.commit()
        admin_engine.dispose()
        app_engine.dispose()
