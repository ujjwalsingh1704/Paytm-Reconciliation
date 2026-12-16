from datetime import date
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["SEED_DEMO"] = "false"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "security_test.db"
    url = "sqlite:///" + db_path.as_posix()
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("SEED_DEMO", "false")

    from app import database, settings as settings_module

    settings_module.settings.database_url = url
    settings_module.settings.seed_demo = False
    test_engine = create_engine(url, connect_args={"check_same_thread": False})
    database.engine = test_engine
    database.SessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    database.Base.metadata.create_all(bind=test_engine)

    from app.database import get_db
    from app.main import app

    def override():
        db = database.SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _signup(client: TestClient, email: str, business: str) -> dict:
    resp = client.post(
        "/api/v1/auth/signup",
        json={"name": "Owner", "email": email, "password": "strong-password-123", "businessName": business},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_scoped_query_and_get_owned_reject_missing_org_or_foreign_rows(client):
    from fastapi import HTTPException
    from app.database import SessionLocal, get_owned_or_404, scoped_query
    from app.models import Batch, User

    acct_a = _signup(client, "a@scoped.example", "Tenant A")
    acct_b = _signup(client, "b@scoped.example", "Tenant B")
    org_a = acct_a["organization"]["id"]
    org_b = acct_b["organization"]["id"]

    with SessionLocal() as db:
        with pytest.raises(ValueError):
            scoped_query(db, Batch, "")
        with pytest.raises(TypeError):
            scoped_query(db, User, org_a)

        b_batch = Batch(
            org_id=org_b,
            batch_code="BAT-B-001",
            flow="prepaid",
            provider="razorpay",
            batch_date=date(2026, 12, 1),
            due_date=date(2026, 12, 3),
        )
        db.add(b_batch)
        db.commit()

        assert scoped_query(db, Batch, org_a).count() == 0
        assert scoped_query(db, Batch, org_b).count() == 1
        with pytest.raises(HTTPException) as exc:
            get_owned_or_404(db, Batch, b_batch.id, org_a)
        assert exc.value.status_code == 404


def test_full_cross_tenant_endpoint_isolation(client):
    from app.database import SessionLocal
    from app.models import BankTransaction, Batch, Notification, Order, RecoveryCase, Refund

    acct_a = _signup(client, "alpha@iso.example", "Alpha Co")
    acct_b = _signup(client, "beta@iso.example", "Beta Co")
    org_b = acct_b["organization"]["id"]

    with SessionLocal() as db:
        batch_b = Batch(
            org_id=org_b,
            batch_code="SET-BETA-1",
            flow="prepaid",
            provider="razorpay",
            batch_date="2026-12-01",
            due_date="2026-12-03",
            utr="UTR-BETA-1",
            source_net_paise=97640,
        )
        db.add(batch_b)
        db.flush()
        order_b = Order(
            org_id=org_b,
            batch_id=batch_b.id,
            order_number="BETA-ORD-1",
            order_date="2026-12-01",
            payment_type="prepaid",
            provider="razorpay",
            gross_paise=100000,
            expected_net_paise=97640,
        )
        txn_b = BankTransaction(org_id=org_b, txn_date="2026-12-03", amount_paise=97640, utr="UTR-BETA-1")
        refund_b = Refund(
            org_id=org_b,
            refund_code="RFD-BETA-1",
            order_number="BETA-ORD-1",
            provider="razorpay",
            payment_type="prepaid",
            refund_date="2026-12-02",
            amount_paise=10000,
            expected_paise=10000,
        )
        case_b = RecoveryCase(
            org_id=org_b,
            case_code="REC-BETA-1",
            batch_id=batch_b.id,
            amount_paise=5000,
            issue_type="INCORRECT_FEE",
            counterparty="Razorpay",
            deadline="2026-12-15",
        )
        note_b = Notification(org_id=org_b, kind="delay", title="Beta delay", body="Secret beta body")
        db.add_all([order_b, txn_b, refund_b, case_b, note_b])
        db.commit()
        ids = {
            "batch": batch_b.id,
            "order": order_b.id,
            "txn": txn_b.id,
            "case": case_b.id,
            "note": note_b.id,
        }

    headers_a = {"Authorization": f"Bearer {acct_a['token']}"}

    assert client.get(f"/api/v1/reconciliation/batches/{ids['batch']}", headers=headers_a).status_code == 404
    assert client.get(f"/api/v1/orders/{ids['order']}", headers=headers_a).status_code == 404
    assert client.post(f"/api/v1/bank-transactions/{ids['txn']}/confirm", headers=headers_a).status_code == 404
    assert client.post(f"/api/v1/bank-transactions/{ids['txn']}/link", headers=headers_a, json={"batchId": ids["batch"]}).status_code == 404
    assert client.get(f"/api/v1/recovery-cases/{ids['case']}", headers=headers_a).status_code == 404
    assert client.post(f"/api/v1/recovery-cases/{ids['case']}/status", headers=headers_a, json={"status": "approved"}).status_code == 404
    assert client.post(f"/api/v1/notifications/{ids['note']}/read", headers=headers_a).status_code == 404

    assert client.get("/api/v1/reconciliation/batches", headers=headers_a).json()["total"] == 0
    assert client.get("/api/v1/refunds", headers=headers_a).json()["total"] == 0
    assert client.get("/api/v1/recovery-cases", headers=headers_a).json()["total"] == 0
    assert client.get("/api/v1/notifications", headers=headers_a).json()["total"] == 0
    assert client.get("/api/v1/search?q=BETA", headers=headers_a).json()["items"] == []


def test_mfa_secret_is_encrypted_at_rest_and_still_verifies(client):
    from app.database import SessionLocal
    from app.models import User
    from app.totp import code_at

    acct = _signup(client, "mfa-enc@iso.example", "Encrypted MFA Org")
    headers = {"Authorization": f"Bearer {acct['token']}"}

    enroll = client.post("/api/v1/auth/mfa", headers=headers)
    assert enroll.status_code == 200
    plain_secret = enroll.json()["secret"]

    with SessionLocal() as db:
        user = db.get(User, acct["user"]["id"])
        assert user is not None
        assert user.mfa_secret is not None
        assert user.mfa_secret.startswith("enc:v1:")
        assert plain_secret not in user.mfa_secret

    verify = client.post("/api/v1/auth/mfa/verify", headers=headers, json={"code": code_at(plain_secret)})
    assert verify.status_code == 200
    assert verify.json()["mfaEnabled"] is True

    login_ok = client.post(
        "/api/v1/auth/login",
        json={"email": "mfa-enc@iso.example", "password": "strong-password-123", "mfaCode": code_at(plain_secret)},
    )
    assert login_ok.status_code == 200


def test_native_date_columns_and_uniform_pagination_envelopes(client):
    from app.database import SessionLocal
    from app.models import Batch, Notification, Order, RateCard, RecoveryCase, Refund

    acct = _signup(client, "dates@iso.example", "Dates Org")
    org_id = acct["organization"]["id"]
    headers = {"Authorization": f"Bearer {acct['token']}"}

    with SessionLocal() as db:
        batch = Batch(
            org_id=org_id,
            batch_code="BAT-DATE-1",
            flow="cod",
            provider="shiprocket",
            batch_date="2026-12-05",
            due_date="2026-12-10",
            source_net_paise=45000,
        )
        db.add(batch)
        db.flush()
        order = Order(
            org_id=org_id,
            batch_id=batch.id,
            order_number="ORD-DATE-1",
            order_date=date(2026, 12, 4),
            payment_type="cod",
            provider="shopify",
            courier="shiprocket",
            gross_paise=50000,
            expected_net_paise=45000,
        )
        card = RateCard(
            org_id=org_id,
            provider="shiprocket",
            label="Shiprocket COD",
            fee_bps=180,
            fixed_fee_paise=3500,
            gst_percent=18,
            settlement_days=5,
            effective_from="2026-11-01",
        )
        refund = Refund(
            org_id=org_id,
            refund_code="RFD-DATE-1",
            order_number="ORD-DATE-1",
            provider="shiprocket",
            payment_type="cod",
            refund_date="2026-12-06",
            amount_paise=50000,
            expected_paise=50000,
        )
        case = RecoveryCase(
            org_id=org_id,
            case_code="REC-DATE-1",
            batch_id=batch.id,
            amount_paise=1000,
            issue_type="WEIGHT_DISCREPANCY",
            counterparty="Shiprocket",
            deadline="2026-12-20",
        )
        for idx in range(3):
            db.add(Notification(org_id=org_id, kind="delay", title=f"Note {idx}", body="Check"))
        db.add_all([order, card, refund, case])
        db.commit()

        db.refresh(batch)
        db.refresh(order)
        db.refresh(card)
        assert isinstance(batch.batch_date, date)
        assert isinstance(batch.due_date, date)
        assert isinstance(order.order_date, date)
        assert isinstance(card.effective_from, date)

    for path in (
        "/api/v1/reconciliation/batches?page=1&pageSize=1",
        "/api/v1/refunds?page=1&pageSize=1",
        "/api/v1/recovery-cases?page=1&pageSize=1",
        "/api/v1/notifications?page=1&pageSize=2",
        "/api/v1/reports?page=1&pageSize=3",
        "/api/v1/reports/schedules?page=1&pageSize=1",
        "/api/v1/reconciliation/filters?page=1&pageSize=1",
        "/api/v1/assistant/messages?page=1&pageSize=1",
        "/api/v1/search?q=BAT-DATE&page=1&pageSize=1",
    ):
        resp = client.get(path, headers=headers)
        assert resp.status_code == 200, f"{path} -> {resp.text}"
        payload = resp.json()
        for key in ("items", "total", "page", "pageSize", "hasMore"):
            assert key in payload, f"Missing {key} in {path}"
