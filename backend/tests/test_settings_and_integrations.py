import hashlib
import hmac
import json
import os

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["SEED_DEMO"] = "false"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "l8_l9_test.db"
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


def test_versioned_rate_cards_api_keys_prefs_and_audit_filtering(client):
    acct = _signup(client, "ops8@l8.example", "Ops8 Co")
    headers = {"Authorization": f"Bearer {acct['token']}"}

    r1 = client.post(
        "/api/v1/settings/rate-cards",
        headers=headers,
        json={"provider": "razorpay", "label": "Standard v1", "feeBps": 200, "fixedFeePaise": 0, "gstPercent": 18, "settlementDays": 2, "effectiveFrom": "2026-11-01"},
    )
    assert r1.status_code == 200
    assert r1.json()["version"] == 1

    r2 = client.post(
        "/api/v1/settings/rate-cards",
        headers=headers,
        json={"provider": "razorpay", "label": "Negotiated v2", "feeBps": 175, "fixedFeePaise": 0, "gstPercent": 18, "settlementDays": 2, "effectiveFrom": "2026-12-01"},
    )
    assert r2.status_code == 200
    assert r2.json()["version"] == 2

    created_key = client.post("/api/v1/settings/api-keys", headers=headers, json={"name": "Tally Sync"})
    assert created_key.status_code == 200
    assert created_key.json()["secretKey"].startswith("rt_live_")
    key_id = created_key.json()["id"]

    revoked = client.delete(f"/api/v1/settings/api-keys/{key_id}", headers=headers)
    assert revoked.status_code == 200

    prefs = client.put(
        "/api/v1/settings/notification-preferences",
        headers=headers,
        json={"emailDelays": False, "emailFailedImports": True, "emailDeadlines": True, "emailReports": False},
    )
    assert prefs.status_code == 200

    filtered = client.get("/api/v1/settings?auditAction=API_KEY_REVOKED", headers=headers)
    assert filtered.status_code == 200
    body = filtered.json()
    assert len(body["audit"]) == 1
    assert body["audit"][0]["action"] == "API_KEY_REVOKED"
    assert body["notificationPreferences"]["emailDelays"] is False
    assert body["apiKeys"][0]["revokedAt"] is not None


def test_razorpay_webhook_signature_and_shiprocket_adapter(client):
    from app.database import SessionLocal
    from app.integrations.shiprocket import sync_remittances
    from app.models import Batch, DataSource, Order
    from app.settings import settings

    payload = json.dumps({"event": "settlement.processed"}).encode("utf-8")
    bad = client.post("/api/v1/webhooks/razorpay", content=payload, headers={"X-Razorpay-Signature": "bad-sig"})
    assert bad.status_code == 401

    sig = hmac.new(settings.jwt_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    good = client.post("/api/v1/webhooks/razorpay", content=payload, headers={"X-Razorpay-Signature": sig})
    assert good.status_code == 200
    assert good.json()["receivedEvent"] == "settlement.processed"

    acct = _signup(client, "sr@l9.example", "Shiprocket Co")
    org_id = acct["organization"]["id"]

    with SessionLocal() as db:
        src = DataSource(org_id=org_id, provider="shiprocket", status="connected")
        db.add(src)
        db.add(
            Order(
                org_id=org_id,
                order_number="SR-ORD-1",
                order_date="2026-12-01",
                payment_type="cod",
                provider="shopify",
                courier="shiprocket",
                awb="SR_AWB_1001",
                gross_paise=150000,
            )
        )
        db.commit()

        transport = httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "crf_id": "CRF-9001",
                            "remitted_amount": "1420.50",
                            "freight_charges": "55.00",
                            "remittance_date": "2026-12-05",
                            "utr": "HDFCR5202612051122",
                            "awbs": ["SR_AWB_1001"],
                        }
                    ]
                },
            )
        )
        result = sync_remittances(db, src, "fake-token", transport=transport)
        assert result == {"remittances": 1, "ordersLinked": 1}
        batch = db.query(Batch).filter(Batch.org_id == org_id, Batch.batch_code == "CRF-9001").one()
        assert batch.source_net_paise == 142050
        assert batch.source_fee_paise == 5500
