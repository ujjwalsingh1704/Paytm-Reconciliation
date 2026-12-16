from datetime import date, timedelta
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["SEED_DEMO"] = "false"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "l4_l5_test.db"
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
        json={"name": "Finance Lead", "email": email, "password": "strong-password-123", "businessName": business},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_reuploading_identical_csv_is_idempotent_and_versions_mapping(client):
    acct = _signup(client, "idem@l4.example", "Idempotent Co")
    headers = {"Authorization": f"Bearer {acct['token']}"}
    csv_body = "Ref No,Gross INR,Channel,Created\nORD-501,1200.00,prepaid,2026-12-05\n"
    mapping = '{"order_number":"ref no","amount":"gross inr","payment_type":"channel","order_date":"created"}'

    first = client.post(
        "/api/v1/uploads",
        headers=headers,
        data={"kind": "orders", "mapping": mapping},
        files={"file": ("orders.csv", csv_body, "text/csv")},
    )
    assert first.status_code == 200, first.text
    assert first.json()["rowsSaved"] == 1

    # Re-uploading exact same file must be a no-op
    second = client.post(
        "/api/v1/uploads",
        headers=headers,
        data={"kind": "orders", "mapping": mapping},
        files={"file": ("orders.csv", csv_body, "text/csv")},
    )
    assert second.status_code == 200, second.text
    assert second.json()["duplicateFile"] is True
    assert second.json()["rowsSaved"] == 0

    # Preview on a new file with matching headers reuses saved mapping version
    preview = client.post(
        "/api/v1/uploads/preview",
        headers=headers,
        data={"kind": "orders"},
        files={"file": ("orders_next.csv", "Ref No,Gross INR,Channel,Created\nORD-502,900,cod,2026-12-06\n", "text/csv")},
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["savedMappingVersion"] == 1
    assert preview.json()["suggestedMapping"]["order_number"] == "ref no"


def test_broken_csv_returns_plain_language_validation_message(client):
    acct = _signup(client, "broken@l4.example", "Broken File Co")
    headers = {"Authorization": f"Bearer {acct['token']}"}
    resp = client.post(
        "/api/v1/uploads",
        headers=headers,
        data={"kind": "orders"},
        files={"file": ("bad.csv", "foo,bar\n1,2\n", "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "failed"
    assert "missing required columns" in resp.json()["message"].lower()


def test_missing_rate_card_produces_explicit_gap_without_silent_fallback(client):
    acct = _signup(client, "norate@l5.example", "No Rate Co")
    headers = {"Authorization": f"Bearer {acct['token']}"}
    org_id = acct["organization"]["id"]

    upload = client.post(
        "/api/v1/uploads",
        headers=headers,
        data={"kind": "orders"},
        files={"file": ("orders.csv", "order_number,amount,payment_type,order_date,provider\nORD-R1,1000.00,prepaid,2026-12-01,razorpay\n", "text/csv")},
    )
    assert upload.status_code == 200

    from app.database import SessionLocal
    from app.engine import recompute_order_expectation
    from app.models import Order

    with SessionLocal() as db:
        order = db.query(Order).filter(Order.org_id == org_id, Order.order_number == "ORD-R1").one()
        had_card = recompute_order_expectation(db, order)
        assert had_card is False
        assert order.fee_paise == 0
        assert order.gst_paise == 0
        assert order.expected_net_paise == 100000

    sources = client.get("/api/v1/data-sources", headers=headers).json()
    assert any("no rate card configured for razorpay" in g["title"].lower() for g in sources["gaps"])


def test_matching_tiers_and_ambiguous_candidate_safety(client):
    acct = _signup(client, "match@l5.example", "Matching Co")
    headers = {"Authorization": f"Bearer {acct['token']}"}
    org_id = acct["organization"]["id"]

    from app.database import SessionLocal
    from app.matching import run_matching_tiers
    from app.models import BankTransaction, Batch

    with SessionLocal() as db:
        b1 = Batch(
            org_id=org_id,
            batch_code="SET-T1-100",
            flow="prepaid",
            provider="razorpay",
            batch_date="2026-12-01",
            due_date="2026-12-03",
            utr="HDFCR99887766",
            source_net_paise=50000,
        )
        # Two batches with identical amount & close dates to test ambiguity guard
        b2 = Batch(
            org_id=org_id,
            batch_code="REM-AMB-1",
            flow="cod",
            provider="delhivery",
            batch_date="2026-12-02",
            due_date="2026-12-05",
            utr="",
            source_net_paise=75000,
        )
        b3 = Batch(
            org_id=org_id,
            batch_code="REM-AMB-2",
            flow="cod",
            provider="shiprocket",
            batch_date="2026-12-02",
            due_date="2026-12-05",
            utr="",
            source_net_paise=75000,
        )
        db.add_all([b1, b2, b3])
        db.flush()

        # Confirmed exact UTR transaction -> Tier 1 auto-links
        t1 = BankTransaction(
            org_id=org_id,
            txn_date="2026-12-03",
            amount_paise=50000,
            utr="HDFCR99887766",
            description="NEFT RAZORPAY",
            confirmed=True,
        )
        # Ambiguous amount+window transaction -> NEVER auto-linked
        t_amb = BankTransaction(
            org_id=org_id,
            txn_date="2026-12-04",
            amount_paise=75000,
            utr="UNKNOWN123",
            description="NEFT COD CREDIT",
            confirmed=True,
        )
        db.add_all([t1, t_amb])
        db.commit()

        result = run_matching_tiers(db, org_id)
        assert result["autoLinked"] == 1
        db.refresh(t1)
        db.refresh(t_amb)
        assert t1.batch_id == b1.id
        assert t1.match_rule == "EXACT_UTR_AND_BATCH_ID"
        assert t1.confidence == 100
        assert t_amb.batch_id is None
        assert t_amb.confidence < 80
        t_amb_id = t_amb.id

    rejected = client.post(f"/api/v1/bank-transactions/{t_amb_id}/reject", headers=headers)
    assert rejected.status_code == 200
    assert rejected.json()["reviewStatus"] == "rejected_candidate"
    assert rejected.json()["confidence"] == 0


def test_partial_settlement_and_timezone_due_date_edge(client):
    from app.engine import classify_batch
    from app.models import Batch

    today = date(2026, 12, 15)
    b_partial = Batch(
        org_id="org_test",
        batch_code="SET-PART",
        flow="prepaid",
        provider="razorpay",
        batch_date=today - timedelta(days=3),
        due_date=today - timedelta(days=1),
        source_net_paise=100000,
    )
    assert classify_batch(b_partial, expected=100000, bank=60000, today=today) == "partly_matched"

    b_due_today = Batch(
        org_id="org_test",
        batch_code="SET-DUE",
        flow="cod",
        provider="shiprocket",
        batch_date=today - timedelta(days=4),
        due_date=today,
        source_net_paise=100000,
    )
    assert classify_batch(b_due_today, expected=100000, bank=0, today=today) == "delayed"

    b_due_tomorrow = Batch(
        org_id="org_test",
        batch_code="SET-FUTURE",
        flow="cod",
        provider="shiprocket",
        batch_date=today - timedelta(days=2),
        due_date=today + timedelta(days=1),
        source_net_paise=100000,
    )
    assert classify_batch(b_due_tomorrow, expected=100000, bank=0, today=today) == "not_yet_due"


def test_fresh_workspace_sample_load_and_reconciliation_run(client):
    acct = _signup(client, "nuil@workspace.example", "nuil")
    headers = {"Authorization": f"Bearer {acct['token']}"}

    sample_dl = client.get("/api/v1/samples/refunds.csv")
    assert sample_dl.status_code == 200
    assert "RFD-901" in sample_dl.text

    loaded = client.post("/api/v1/workspace/load-sample", headers=headers)
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["batchesCompared"] == 5
    assert loaded.json()["refundsFlagged"] >= 3

    rerun = client.post("/api/v1/reconciliation/run", headers=headers)
    assert rerun.status_code == 200, rerun.text
    assert rerun.json()["discrepanciesFound"] >= 2
    assert rerun.json()["recoveryCasesTotal"] >= 2

    overview = client.get("/api/v1/overview", headers=headers).json()
    assert overview["orderCount"] == 9
    assert overview["cards"]["expected"]["paise"] > 0
    assert overview["cards"]["received"]["paise"] > 0
    assert overview["cards"]["attention"]["paise"] > 0

    unmatched = client.get("/api/v1/reconciliation/batches?tab=unmatched", headers=headers).json()
    assert unmatched["total"] == 1

    refunds = client.get("/api/v1/refunds", headers=headers).json()
    assert refunds["total"] == 5
    assert refunds["summary"]["duplicatePaise"] > 0
    assert refunds["summary"]["stuckPaise"] > 0

    recovery = client.get("/api/v1/recovery-cases", headers=headers).json()
    assert recovery["total"] >= 2

    ask = client.post("/api/v1/assistant", headers=headers, json={"message": "How much COD money is pending?"}).json()
    assert ask["toolsCalled"] == ["tool_cod_pending"]


def test_batch_upload_orders_then_compares_four_way_regardless_of_upload_order(client):
    from pathlib import Path

    acct = _signup(client, "batch4@workspace.example", "FourWay Co")
    headers = {"Authorization": f"Bearer {acct['token']}"}
    # Add rate cards so expected net matches sample calculations
    for prov, bps, fixed in (("razorpay", 200, 0), ("cashfree", 190, 0), ("delhivery", 150, 4000), ("shiprocket", 180, 3500)):
        client.post(
            "/api/v1/settings/rate-cards",
            headers=headers,
            json={"provider": prov, "label": prov, "feeBps": bps, "fixedFeePaise": fixed, "gstPercent": 18, "settlementDays": 3, "effectiveFrom": "2026-04-01"},
        )

    samples = Path(__file__).resolve().parents[1] / "samples"
    # Upload in reverse order (bank, refunds, settlements, orders) to verify automatic dependency sorting
    files = [
        ("files", ("bank_statement.csv", (samples / "bank_statement.csv").read_bytes(), "text/csv")),
        ("files", ("refunds.csv", (samples / "refunds.csv").read_bytes(), "text/csv")),
        ("files", ("settlements.csv", (samples / "settlements.csv").read_bytes(), "text/csv")),
        ("files", ("orders.csv", (samples / "orders.csv").read_bytes(), "text/csv")),
    ]
    res = client.post("/api/v1/uploads/batch", headers=headers, data={"confirmExactUtr": "true"}, files=files)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["coverage"]["comparisonMode"] == "4-way"
    assert body["comparison"]["batchesCompared"] == 5
    assert body["comparison"]["discrepanciesFound"] >= 2
    assert body["comparison"]["recoveryCasesTotal"] >= 2
    assert body["comparison"]["refundsFlagged"] >= 3


