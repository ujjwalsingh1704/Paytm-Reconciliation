import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["SEED_DEMO"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./backend/data/test-rupeetrace.db"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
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

    from app.main import app
    from app.database import get_db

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


def signup(client, email, business):
    response = client.post(
        "/api/v1/auth/signup",
        json={"name": "Asha Rao", "email": email, "password": "correct-horse", "businessName": business},
    )
    assert response.status_code == 200, response.text
    assert "httponly" in response.headers.get("set-cookie", "").lower()
    return response.json()


def test_money_stays_in_integer_paise():
    from app.money import prepaid_parts

    fee, gst, net = prepaid_parts(2499000, 200, 18)
    assert fee + gst + net == 2499000
    assert isinstance(net, int)


def test_browser_session_cookie_authenticates_and_logout_clears_it(client):
    signup(client, "cookie@one.example", "Cookie workspace")
    # TestClient retains the HttpOnly session cookie from signup, so this
    # request deliberately has no Authorization header.
    response = client.get("/api/v1/me")
    assert response.status_code == 200, response.text
    assert response.json()["user"]["email"] == "cookie@one.example"

    logout = client.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/v1/me").status_code == 401


def test_production_rejects_insecure_auth_defaults():
    from pydantic import ValidationError
    from app.settings import Settings

    with pytest.raises(ValidationError):
        Settings(app_env="production")
    with pytest.raises(ValidationError):
        Settings(app_env="production", jwt_secret="replace-with-output-of-openssl-rand-hex-32", seed_demo=False, expose_dev_tokens=False, auto_create_schema=False)


def test_production_configuration_accepts_private_deployment_settings():
    from app.settings import Settings

    production = Settings(
        app_env="production",
        jwt_secret="unique-production-jwt-secret-value-0123456789abcdef",
        seed_demo=False,
        expose_dev_tokens=False,
        auto_create_schema=False,
        database_url="postgresql+psycopg://rupeetrace_app:private@postgres/rupeetrace",
        migration_database_url="postgresql+psycopg://rupeetrace_admin:private@postgres/rupeetrace",
        postgres_password="a" * 32,
        postgres_app_password="b" * 32,
        credential_encryption_key="A" * 43 + "=",
        async_imports=True,
        redis_url="redis://redis:6379/0",
        smtp_host="smtp.example.com",
        smtp_sender="noreply@example.com",
        public_app_url="https://app.example.com",
        cors_origins="https://app.example.com",
    )
    assert production.app_env == "production"


def test_health_readiness_and_request_id(client):
    response = client.get("/api/v1/health/ready", headers={"x-request-id": "request-test-01"})
    assert response.status_code == 200, response.text
    assert response.headers["x-request-id"] == "request-test-01"
    assert response.json()["dependencies"]["database"] == "ready"
    assert client.get("/api/v1/health/live").json()["ok"] is True


def test_report_schedules_are_workspace_scoped_and_cancellable(client):
    signup(client, "reports@one.example", "Reports workspace")
    created = client.post("/api/v1/reports/schedules", json={
        "reportId": "refunds", "cadence": "weekly", "dateRange": "last_7_days", "recipients": ["finance@example.com"],
    })
    assert created.status_code == 200, created.text
    assert created.json()["active"] is True
    assert created.json()["lastStatus"] == "scheduled"
    listed = client.get("/api/v1/reports/schedules")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1
    assert listed.json()["items"][0]["dateRange"] == "last_7_days"
    assert listed.json()["items"][0]["recipients"] == ["finance@example.com"]
    cancelled = client.delete(f"/api/v1/reports/schedules/{created.json()['id']}")
    assert cancelled.status_code == 200
    assert client.get("/api/v1/reports/schedules").json()["items"][0]["active"] is False


def test_report_schedule_rejects_invalid_recipient(client):
    signup(client, "reports-invalid@one.example", "Reports workspace")
    response = client.post("/api/v1/reports/schedules", json={
        "reportId": "refunds", "cadence": "weekly", "recipients": ["not-an-email"],
    })
    assert response.status_code == 422


def test_provider_connect_does_not_claim_live_integration(client):
    signup(client, "providers@one.example", "Provider workspace")
    assert client.get("/api/v1/data-sources").status_code == 200
    response = client.post("/api/v1/data-sources/shopify/connect")
    assert response.status_code == 501
    assert "file imports are available" in response.json()["error"]["message"].lower()
    rzp_response = client.post("/api/v1/data-sources/razorpay/connect")
    assert rzp_response.status_code == 400


def test_onboarding_progress_persists_workspace_preferences(client):
    account = signup(client, "onboarding@one.example", "New workspace")
    assert account["organization"]["onboardingComplete"] is False
    headers = {"Authorization": f"Bearer {account['token']}"}
    progress = client.post("/api/v1/onboarding", headers=headers, json={
        "step": 2, "businessName": "Northwind Shop", "monthlyOrders": "1,000–5,000",
        "codShare": "About one quarter", "platforms": ["shopify", "razorpay"],
    })
    assert progress.status_code == 200, progress.text
    settings = client.get("/api/v1/settings", headers=headers).json()["organization"]
    assert settings["name"] == "Northwind Shop"
    assert settings["platforms"] == ["shopify", "razorpay"]
    completed = client.post("/api/v1/onboarding", headers=headers, json={"step": 4, "complete": True})
    assert completed.status_code == 200
    assert completed.json()["onboardingComplete"] is True


def test_operations_role_cannot_change_financial_matches_or_read_audit_logs(client):
    account = signup(client, "ops@one.example", "Operations workspace")
    from app.database import SessionLocal
    from app.models import BankTransaction, Membership
    from app.security import make_token

    with SessionLocal() as db:
        member = db.query(Membership).filter(Membership.user_id == account["user"]["id"]).one()
        member.role = "operations"
        txn = BankTransaction(org_id=account["organization"]["id"], txn_date="2026-12-01", amount_paise=10000, utr="OPS-UTR")
        db.add(txn)
        db.commit()
        token = make_token(account["user"]["id"], account["organization"]["id"], "operations")
        txn_id = txn.id

    headers = {"Authorization": f"Bearer {token}"}
    denied = client.post(f"/api/v1/bank-transactions/{txn_id}/confirm", headers=headers)
    assert denied.status_code == 403
    upload_denied = client.post(
        "/api/v1/uploads/preview",
        headers=headers,
        files={"file": ("orders.csv", "order_number,amount\nORD-1,100\n", "text/csv")},
    )
    assert upload_denied.status_code == 403
    invite_denied = client.post("/api/v1/settings/invites", headers=headers, json={"name": "New member", "email": "new@one.example", "role": "finance"})
    assert invite_denied.status_code == 403
    settings = client.get("/api/v1/settings", headers=headers)
    assert settings.status_code == 200
    assert settings.json()["audit"] == []


def test_workspace_invite_uses_a_one_time_password_setup_link(client):
    account = signup(client, "invite-owner@one.example", "Invite workspace")
    invited = client.post(
        "/api/v1/settings/invites",
        headers={"Authorization": f"Bearer {account['token']}"},
        json={"name": "Ravi Kumar", "email": "ravi@one.example", "role": "finance"},
    )
    assert invited.status_code == 200, invited.text
    token = invited.json().get("devSetupToken")
    assert token
    reset = client.post("/api/v1/auth/reset-password", json={"token": token, "password": "new-member-password"})
    assert reset.status_code == 200, reset.text
    signed_in = client.post("/api/v1/auth/login", json={"email": "ravi@one.example", "password": "new-member-password"})
    assert signed_in.status_code == 200, signed_in.text
    assert signed_in.json()["role"] == "finance"
    from app.database import SessionLocal
    from app.models import User
    with SessionLocal() as db:
        assert db.query(User).filter(User.email == "ravi@one.example").one().email_verified is True


def test_scheduled_report_date_range_is_previous_calendar_month():
    from datetime import datetime, timezone
    from app.reporting import schedule_dates

    assert schedule_dates("previous_month", datetime(2026, 12, 15, tzinfo=timezone.utc)) == ("2026-11-01", "2026-11-30")


def test_tenant_cannot_read_another_batch(client):
    first = signup(client, "a@one.example", "One")
    second = signup(client, "b@two.example", "Two")
    created = client.post(
        "/api/v1/uploads",
        headers={"Authorization": f"Bearer {first['token']}"},
        files={"file": ("orders.csv", "order_number,amount,payment_type,order_date\nA-1,100.50,prepaid,2026-12-01\n", "text/csv")},
    )
    assert created.status_code == 200, created.text
    foreign = client.get("/api/v1/overview", headers={"Authorization": f"Bearer {second['token']}"})
    assert foreign.status_code == 200
    assert foreign.json()["orderCount"] == 0


def test_order_import_preview_suggests_common_columns(client):
    account = signup(client, "preview@one.example", "Preview workspace")
    response = client.post(
        "/api/v1/uploads/preview",
        headers={"Authorization": f"Bearer {account['token']}"},
        files={"file": ("orders.csv", "Name,Total,Payment Method\n#1001,1250.00,COD\n", "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["suggestedMapping"]["order_number"] == "name"
    assert response.json()["suggestedMapping"]["amount"] == "total"
    assert response.json()["sample"][0]["payment method"] == "COD"


def test_order_import_applies_user_selected_column_mapping(client):
    account = signup(client, "mapped-import@one.example", "Mapped import workspace")
    response = client.post(
        "/api/v1/uploads",
        headers={"Authorization": f"Bearer {account['token']}"},
        data={"mapping": '{"order_number":"external ref","amount":"net total","payment_type":"channel","order_date":"created"}'},
        files={"file": ("orders.csv", "External Ref,Net Total,Channel,Created\nINV-77,1500.25,COD,2026-11-30\n", "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["rowsSaved"] == 1
    assert response.json()["status"] == "completed"
    assert "Imported 1 orders" in response.json()["message"]


def test_settlement_import_creates_reconciliation_batches(client):
    account = signup(client, "settlement-import@one.example", "Settlement workspace")
    order_upload = client.post(
        "/api/v1/uploads",
        headers={"Authorization": f"Bearer {account['token']}"},
        files={"file": ("orders.csv", "order_number,amount,payment_type,order_date\nORD-102,500,cod,2026-12-01\nORD-103,500,cod,2026-12-01\n", "text/csv")},
    )
    assert order_upload.status_code == 200, order_upload.text
    response = client.post(
        "/api/v1/uploads",
        headers={"Authorization": f"Bearer {account['token']}"},
        data={"kind": "settlements", "mapping": '{"batch_code":"payout","net_amount":"net","flow":"type","order_number":"order","batch_date":"date","utr":"utr"}'},
        files={"file": ("payouts.csv", "Payout,Net,Type,Order,Date,UTR\nPAY-102,490.00,cod,ORD-102,2026-12-01,UTR-102\nPAY-102,490.00,cod,ORD-103,2026-12-01,UTR-102\n", "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["rowsSaved"] == 2
    assert "settlement batch" in response.json()["message"]
    from app.database import SessionLocal
    from app.models import Batch, Order
    with SessionLocal() as db:
        batch = db.query(Batch).filter(Batch.org_id == account["organization"]["id"], Batch.batch_code == "PAY-102").one()
        assert batch.source_net_paise == 98000
        assert batch.utr == "UTR-102"
        orders = db.query(Order).filter(Order.org_id == account["organization"]["id"]).all()
        assert len(orders) == 2
        assert all(order.batch_id == batch.id for order in orders)


def test_bank_import_keeps_new_credits_out_of_totals_until_reviewed(client):
    account = signup(client, "bank-import@one.example", "Bank workspace")
    response = client.post(
        "/api/v1/uploads",
        headers={"Authorization": f"Bearer {account['token']}"},
        data={"kind": "bank", "mapping": '{"txn_date":"date","amount":"credit","description":"narration","utr":"reference"}'},
        files={"file": ("statement.csv", "Date,Credit,Narration,Reference\n2026-12-03,980.00,RAZORPAY SETTLEMENT,UTR-303\n", "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["rowsSaved"] == 1
    assert response.json()["needsReview"] is True
    from app.database import SessionLocal
    from app.models import BankTransaction
    with SessionLocal() as db:
        txn = db.query(BankTransaction).filter(BankTransaction.org_id == account["organization"]["id"], BankTransaction.utr == "UTR-303").one()
        assert txn.amount_paise == 98000
        assert txn.confirmed is False
        assert txn.review_status == "needs_review"


def test_batch_list_uses_server_pagination(client):
    account = signup(client, "pages@one.example", "Pages")
    from app.database import SessionLocal
    from app.models import Batch

    with SessionLocal() as db:
        for index in range(3):
            db.add(Batch(
                org_id=account["organization"]["id"],
                batch_code=f"PAGE-{index}", flow="prepaid", provider="razorpay",
                batch_date=f"2026-12-{10 + index:02d}", due_date="2026-12-20",
            ))
        db.commit()
    response = client.get(
        "/api/v1/reconciliation/batches?page=2&pageSize=2",
        headers={"Authorization": f"Bearer {account['token']}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["total"] == 3
    assert response.json()["page"] == 2
    assert len(response.json()["items"]) == 1
    assert response.json()["hasMore"] is False


def test_mfa_requires_a_verified_totp_code(client):
    account = signup(client, "mfa@one.example", "MFA")
    headers = {"Authorization": f"Bearer {account['token']}"}
    enrollment = client.post("/api/v1/auth/mfa", headers=headers)
    assert enrollment.status_code == 200, enrollment.text
    secret = enrollment.json()["secret"]
    assert "code" not in enrollment.json()
    from app.totp import code_at
    code = code_at(secret)
    verified = client.post("/api/v1/auth/mfa/verify", headers=headers, json={"code": code})
    assert verified.status_code == 200, verified.text
    denied = client.post("/api/v1/auth/login", json={"email": "mfa@one.example", "password": "correct-horse"})
    assert denied.status_code == 401
    accepted = client.post("/api/v1/auth/login", json={"email": "mfa@one.example", "password": "correct-horse", "mfaCode": code_at(secret)})
    assert accepted.status_code == 200, accepted.text


def test_expected_matches_rate_card_parts():
    from app.engine import classify_batch
    from app.models import Batch

    batch = Batch(org_id="org", batch_code="X", flow="prepaid", provider="razorpay", batch_date="2026-12-01", due_date="2026-12-03", source_net_paise=1000)
    assert classify_batch(batch, 1000, 1000) == "fully_matched"
    assert classify_batch(batch, 1000, 0) in {"delayed", "not_yet_due"}


def test_excel_report_export_is_a_valid_xlsx_download(client):
    signup(client, "excel@one.example", "Excel workspace")
    response = client.get("/api/v1/reports/refunds/export.xlsx")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert response.content[:2] == b"PK"


def test_public_contact_form_records_a_lead(client):
    response = client.post("/api/v1/public/contact", json={
        "name": "Asha Rao", "email": "asha@example.com", "company": "Example Co",
        "message": "We reconcile gateway settlements and bank credits.",
    })
    assert response.status_code == 200, response.text
    assert response.json() == {"ok": True, "delivery": "recorded"}


def test_password_reset_token_is_single_use_and_email_verification_works(client):
    account = signup(client, "account-actions@one.example", "Account actions")
    verify = client.post("/api/v1/auth/verify-email", params={"token": account["devVerifyToken"]})
    assert verify.status_code == 200, verify.text
    requested = client.post("/api/v1/auth/forgot-password", json={"email": "account-actions@one.example"})
    assert requested.status_code == 200
    token = requested.json()["devResetToken"]
    changed = client.post("/api/v1/auth/reset-password", json={"token": token, "password": "new-secure-password"})
    assert changed.status_code == 200, changed.text
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": "another-password"}).status_code == 400
    assert client.post("/api/v1/auth/login", json={"email": "account-actions@one.example", "password": "new-secure-password"}).status_code == 200


def test_csv_and_excel_cells_are_safe_from_formula_injection():
    from app.routers.reports import _safe_export_cell

    assert _safe_export_cell("=HYPERLINK(\"https://example.invalid\")") == "'=HYPERLINK(\"https://example.invalid\")"
    assert _safe_export_cell("ordinary text") == "ordinary text"
