import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    BankTransaction,
    Batch,
    DataGap,
    DataSource,
    Membership,
    Notification,
    Order,
    Organization,
    RateCard,
    RecoveryCase,
    RecoveryEvent,
    Refund,
    User,
)
from app.database import set_tenant_context
from app.money import cod_parts, prepaid_parts
from app.security import hash_password

DEMO_PASSWORD = "Northstar#2026"


def seed(db: Session) -> None:
    if db.query(User).first():
        return
    org = Organization(
        id="org_northstar",
        name="Northstar Living",
        onboarding_step=9,
        onboarding_complete=True,
        monthly_orders="5,000–10,000",
        cod_share="35–50%",
        platforms=json.dumps(["shopify", "razorpay", "cashfree", "shiprocket", "delhivery"]),
    )
    db.add(org)
    db.flush()
    set_tenant_context(db, org.id)
    users = [
        ("usr_meera", "Meera Iyer", "meera@northstar.example", "owner"),
        ("usr_arjun", "Arjun Shah", "arjun@northstar.example", "finance"),
        ("usr_kabir", "Kabir Menon", "kabir@northstar.example", "operations"),
    ]
    for uid, name, email, role in users:
        db.add(
            User(
                id=uid,
                name=name,
                email=email,
                password_hash=hash_password(DEMO_PASSWORD),
                email_verified=True,
            )
        )
        db.add(Membership(org_id=org.id, user_id=uid, role=role))

    cards = [
        ("razorpay", "Razorpay MDR", 200, 0, 2),
        ("cashfree", "Cashfree MDR", 190, 0, 2),
        ("delhivery", "Delhivery COD", 150, 4000, 7),
        ("shiprocket", "Shiprocket COD", 180, 3500, 5),
    ]
    for provider, label, bps, fixed, days in cards:
        db.add(
            RateCard(
                org_id=org.id,
                provider=provider,
                label=label,
                fee_bps=bps,
                fixed_fee_paise=fixed,
                gst_percent=18,
                settlement_days=days,
                effective_from="2026-04-01",
            )
        )

    def add_order(**kwargs):
        gross = kwargs["gross_paise"]
        if kwargs["payment_type"] == "prepaid":
            bps = 200 if kwargs["provider"] == "razorpay" else 190
            fee, gst, net = prepaid_parts(gross, bps, 18)
            courier = ""
        else:
            bps = 150 if kwargs["courier"] == "delhivery" else 180
            fixed = 4000 if kwargs["courier"] == "delhivery" else 3500
            fee, gst, net = cod_parts(gross, bps, fixed, 18)
        order = Order(
            org_id=org.id,
            fee_paise=fee,
            gst_paise=gst,
            expected_net_paise=net,
            **kwargs,
        )
        db.add(order)
        return order

    # Fully matched Razorpay settlement.
    rp = Batch(
        id="bat_rp_matched",
        org_id=org.id,
        batch_code="SET-RP-2401",
        flow="prepaid",
        provider="razorpay",
        batch_date="2026-12-01",
        due_date="2026-12-03",
        utr="HDFCR52026120188421",
        source_fee_paise=0,
    )
    db.add(rp)
    db.flush()
    rp_orders = [
        add_order(id="ord_1001", batch_id=rp.id, order_number="NS-1001", order_date="2026-11-28", city="Pune", sku="Linen throw", payment_type="prepaid", provider="razorpay", payment_id="pay_RP1001", gross_paise=2499000, fulfillment="delivered", source_row="14"),
        add_order(id="ord_1002", batch_id=rp.id, order_number="NS-1002", order_date="2026-11-28", city="Jaipur", sku="Oak side table", payment_type="prepaid", provider="razorpay", payment_id="pay_RP1002", gross_paise=1845000, fulfillment="delivered", source_row="15"),
        add_order(id="ord_1003", batch_id=rp.id, order_number="NS-1003", order_date="2026-11-29", city="Bengaluru", sku="Ceramic lamp", payment_type="prepaid", provider="razorpay", payment_id="pay_RP1003", gross_paise=820000, fulfillment="delivered", source_row="16"),
    ]
    rp_expected = sum(item.expected_net_paise for item in rp_orders)
    rp.source_net_paise = rp_expected
    rp.source_fee_paise = sum(item.fee_paise + item.gst_paise for item in rp_orders)
    db.add(
        BankTransaction(
            id="bnk_rp",
            org_id=org.id,
            batch_id=rp.id,
            txn_date="2026-12-03",
            amount_paise=rp_expected,
            utr="HDFCR52026120188421",
            description="NEFT RAZORPAY SOFTWARE SET-RP-2401",
            match_rule="EXACT_UTR_AND_BATCH_ID",
            confidence=100,
            suggested_provider="razorpay",
            review_status="matched",
            source_file="hdfc-nov-dec.csv",
        )
    )

    # Cashfree reported a deduction the rate card does not explain.
    cf = Batch(
        id="bat_cf_short",
        org_id=org.id,
        batch_code="SET-CF-1184",
        flow="prepaid",
        provider="cashfree",
        batch_date="2026-12-04",
        due_date="2026-12-06",
        utr="HDFCR52026120444190",
        source_extra_paise=1860000,
    )
    db.add(cf)
    db.flush()
    cf_orders = [
        add_order(id="ord_1101", batch_id=cf.id, order_number="NS-1101", order_date="2026-12-02", city="Mumbai", sku="Wool rug 5x7", payment_type="prepaid", provider="cashfree", payment_id="pay_CF1101", gross_paise=8999000, fulfillment="delivered", source_row="4"),
        add_order(id="ord_1102", batch_id=cf.id, order_number="NS-1102", order_date="2026-12-02", city="Kochi", sku="Cane chair", payment_type="prepaid", provider="cashfree", payment_id="pay_CF1102", gross_paise=3250000, issue_paise=1860000, reason="UNEXPECTED_DEDUCTION", fulfillment="delivered", source_row="5"),
    ]
    cf_expected = sum(item.expected_net_paise for item in cf_orders)
    cf.source_net_paise = cf_expected - 1860000
    cf.source_fee_paise = sum(item.fee_paise + item.gst_paise for item in cf_orders)
    db.add(
        BankTransaction(
            id="bnk_cf",
            org_id=org.id,
            batch_id=cf.id,
            txn_date="2026-12-06",
            amount_paise=cf.source_net_paise,
            utr="HDFCR52026120444190",
            description="NEFT CASHFREE SET-CF-1184",
            match_rule="EXACT_UTR_AND_BATCH_ID",
            confidence=100,
            suggested_provider="cashfree",
            review_status="matched",
            source_file="hdfc-nov-dec.csv",
        )
    )

    # Delhivery remittance past due, nothing in the bank.
    dl = Batch(
        id="bat_dl_delayed",
        org_id=org.id,
        batch_code="REM-DL-882",
        flow="cod",
        provider="delhivery",
        batch_date="2026-11-28",
        due_date="2026-12-05",
        utr="",
    )
    db.add(dl)
    db.flush()
    dl_orders = [
        add_order(id="ord_2001", batch_id=dl.id, order_number="NS-2001", order_date="2026-11-24", city="Lucknow", sku="Planter set", payment_type="cod", provider="shopify", courier="delhivery", awb="DLV88412001", gross_paise=349900, fulfillment="delivered", source_row="40"),
        add_order(id="ord_2002", batch_id=dl.id, order_number="NS-2002", order_date="2026-11-25", city="Indore", sku="Brass tray", payment_type="cod", provider="shopify", courier="delhivery", awb="DLV88412002", gross_paise=528000, fulfillment="delivered", source_row="41"),
        add_order(id="ord_2003", batch_id=dl.id, order_number="NS-2003", order_date="2026-11-25", city="Nagpur", sku="Cotton quilt", payment_type="cod", provider="shopify", courier="delhivery", awb="DLV88412003", gross_paise=215000, fulfillment="delivered", source_row="42"),
    ]
    dl_expected = sum(item.expected_net_paise for item in dl_orders)
    dl.source_net_paise = dl_expected
    dl.source_fee_paise = sum(item.fee_paise + item.gst_paise for item in dl_orders)

    # Shiprocket weight deduction vs rate card.
    sr = Batch(
        id="bat_sr_weight",
        org_id=org.id,
        batch_code="REM-SR-441",
        flow="cod",
        provider="shiprocket",
        batch_date="2026-12-08",
        due_date="2026-12-11",
        utr="HDFCR52026121122001",
        source_extra_paise=1250000,
    )
    db.add(sr)
    db.flush()
    sr_orders = [
        add_order(id="ord_2101", batch_id=sr.id, order_number="NS-2101", order_date="2026-12-04", city="Ahmedabad", sku="Dining bench", payment_type="cod", provider="shopify", courier="shiprocket", awb="SR4419001", gross_paise=749900, fulfillment="delivered", source_row="8"),
        add_order(id="ord_2102", batch_id=sr.id, order_number="NS-2102", order_date="2026-12-05", city="Surat", sku="Bookshelf", payment_type="cod", provider="shopify", courier="shiprocket", awb="SR4419002", gross_paise=4599000, issue_paise=1250000, reason="WEIGHT_DISCREPANCY", fulfillment="delivered", source_row="9"),
    ]
    sr_expected = sum(item.expected_net_paise for item in sr_orders)
    sr.source_net_paise = sr_expected - 1250000
    sr.source_fee_paise = sum(item.fee_paise + item.gst_paise for item in sr_orders)
    db.add(
        BankTransaction(
            id="bnk_sr",
            org_id=org.id,
            batch_id=sr.id,
            txn_date="2026-12-11",
            amount_paise=sr.source_net_paise,
            utr="HDFCR52026121122001",
            description="NEFT SHIPROCKET REM-SR-441",
            match_rule="EXACT_UTR_AND_BATCH_ID",
            confidence=100,
            suggested_provider="shiprocket",
            review_status="matched",
            source_file="hdfc-nov-dec.csv",
        )
    )

    # Inside the window. Reported, not due.
    ny = Batch(
        id="bat_rp_open",
        org_id=org.id,
        batch_code="SET-RP-2418",
        flow="prepaid",
        provider="razorpay",
        batch_date="2026-12-13",
        due_date="2026-12-16",
        utr="HDFCR52026121300991",
    )
    db.add(ny)
    db.flush()
    ny_orders = [
        add_order(id="ord_1201", batch_id=ny.id, order_number="NS-1201", order_date="2026-12-12", city="Chennai", sku="Table runner", payment_type="prepaid", provider="razorpay", payment_id="pay_RP1201", gross_paise=189900, fulfillment="delivered", source_row="2"),
    ]
    ny.source_net_paise = sum(item.expected_net_paise for item in ny_orders)
    ny.source_fee_paise = sum(item.fee_paise + item.gst_paise for item in ny_orders)

    # October batch so the previous period comparison is not zero.
    old = Batch(
        id="bat_rp_oct",
        org_id=org.id,
        batch_code="SET-RP-1988",
        flow="prepaid",
        provider="razorpay",
        batch_date="2026-10-18",
        due_date="2026-10-20",
        utr="HDFCR52026101810001",
    )
    db.add(old)
    db.flush()
    old_orders = [
        add_order(id="ord_0901", batch_id=old.id, order_number="NS-0901", order_date="2026-10-16", city="Delhi", sku="Floor mirror", payment_type="prepaid", provider="razorpay", payment_id="pay_RP0901", gross_paise=5600000, fulfillment="delivered", source_row="1"),
    ]
    old_expected = sum(item.expected_net_paise for item in old_orders)
    old.source_net_paise = old_expected
    db.add(
        BankTransaction(
            org_id=org.id,
            batch_id=old.id,
            txn_date="2026-10-20",
            amount_paise=old_expected,
            utr="HDFCR52026101810001",
            description="NEFT RAZORPAY SET-RP-1988",
            match_rule="EXACT_UTR_AND_BATCH_ID",
            confidence=100,
            suggested_provider="razorpay",
            review_status="matched",
        )
    )

    db.add(
        BankTransaction(
            id="bnk_unmatched",
            org_id=org.id,
            batch_id=None,
            txn_date="2026-12-08",
            amount_paise=8425000,
            utr="HDFCN52026120877310",
            description="NEFT CASHFREE PAYMENTS SETTLEMENT",
            match_rule="UNMATCHED",
            confidence=62,
            suggested_provider="cashfree",
            review_status="needs_review",
            source_file="hdfc-dec-08.csv",
        )
    )

    refunds = [
        ("RFD-01", "NS-1008", "razorpay", "prepaid", "2026-12-02", 149900, 149900, "received", "completed", "", "Pune", "", "Refund matches the return."),
        ("RFD-02", "NS-1044", "razorpay", "prepaid", "2026-11-30", 89900, 89900, "not_received", "completed", "refund_without_return", "Mumbai", "delhivery", "Gateway refunded the payment. No return is recorded."),
        ("RFD-03", "NS-1044", "razorpay", "prepaid", "2026-12-01", 89900, 89900, "not_received", "completed", "duplicate_refund", "Mumbai", "delhivery", "Second refund against the same order."),
        ("RFD-04", "NS-1070", "cashfree", "prepaid", "2026-11-20", 240000, 240000, "received", "pending", "stuck_refund", "Jaipur", "shiprocket", "Return arrived. Refund has been pending for more than 14 days."),
        ("RFD-05", "NS-1088", "razorpay", "prepaid", "2026-12-07", 180000, 220000, "received", "completed", "amount_mismatch", "Bengaluru", "", "Refund is ₹400 less than the order net."),
        ("RFD-06", "NS-1092", "cashfree", "cod", "2026-12-03", 349900, 349900, "received", "completed", "fee_not_reversed", "Indore", "delhivery", "COD fee was kept after the order was returned."),
    ]
    for code, number, provider, ptype, when, amount, expected, ret, pay, issue, city, courier, note in refunds:
        db.add(
            Refund(
                org_id=org.id,
                refund_code=code,
                order_number=number,
                provider=provider,
                payment_type=ptype,
                refund_date=when,
                amount_paise=amount,
                expected_paise=expected,
                return_status=ret,
                payment_status=pay,
                issue=issue,
                city=city,
                courier=courier,
                note=note,
            )
        )

    draft_cf = (
        "Hello Cashfree support,\n\n"
        "Settlement SET-CF-1184, UTR HDFCR52026120444190, credits the bank with the amount you reported. "
        "That amount is ₹18,600.00 below the net we calculate from the active Cashfree rate card for orders NS-1101 and NS-1102. "
        "Please share the deduction breakup or reverse the unexplained amount.\n\n"
        "Northstar Living"
    )
    case_cf = RecoveryCase(
        id="case_cf",
        org_id=org.id,
        case_code="REC-104",
        batch_id=cf.id,
        amount_paise=1860000,
        issue_type="UNEXPECTED_DEDUCTION",
        counterparty="Cashfree",
        deadline="2026-12-18",
        status="ready_for_review",
        owner_name="Arjun Shah",
        order_numbers="NS-1101, NS-1102",
        evidence=json.dumps(
            [
                "Orders NS-1101 and NS-1102",
                "Settlement SET-CF-1184",
                "UTR HDFCR52026120444190",
                "Rate card Cashfree MDR, effective 1 Apr 2026",
                "Bank credit on 6 Dec 2026 matches the source-reported net, not the expected net",
            ]
        ),
        draft=draft_cf,
    )
    db.add(case_cf)
    db.flush()
    db.add(RecoveryEvent(org_id=org.id, case_id=case_cf.id, actor="System", action="Case opened from the settlement comparison.", at=datetime(2026, 12, 6, 8, 30, tzinfo=timezone.utc)))
    db.add(RecoveryEvent(org_id=org.id, case_id=case_cf.id, actor="Arjun Shah", action="Marked ready for review.", at=datetime(2026, 12, 7, 5, 10, tzinfo=timezone.utc)))

    case_sr = RecoveryCase(
        id="case_sr",
        org_id=org.id,
        case_code="REC-111",
        batch_id=sr.id,
        amount_paise=1250000,
        issue_type="WEIGHT_DISCREPANCY",
        counterparty="Shiprocket",
        deadline="2026-12-20",
        status="approved",
        owner_name="Kabir Menon",
        order_numbers="NS-2102",
        evidence=json.dumps(
            [
                "AWB SR4419002",
                "Remittance REM-SR-441",
                "Bank credit is short by the same amount the remittance deducted",
                "Charged weight was not on the rate card",
            ]
        ),
        draft="Hello Shiprocket,\n\nRemittance REM-SR-441 deducted ₹12,500.00 on AWB SR4419002 (order NS-2102) as a weight adjustment. Our booked weight does not support that charge. Please share the weight slip or refund the deduction.\n\nNorthstar Living",
        approved_for_send=False,
    )
    db.add(case_sr)
    db.flush()
    db.add(RecoveryEvent(org_id=org.id, case_id=case_sr.id, actor="Kabir Menon", action="Approved the dispute draft. It has not been sent.", at=datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc)))

    case_old = RecoveryCase(
        id="case_old",
        org_id=org.id,
        case_code="REC-088",
        amount_paise=640000,
        issue_type="INCORRECT_FEE",
        counterparty="Razorpay",
        deadline="2026-11-02",
        status="recovered",
        owner_name="Arjun Shah",
        order_numbers="NS-0840",
        evidence=json.dumps(["October fee reversal advice", "Bank credit 2 Nov 2026"]),
        draft="Recovered. Kept for the audit trail.",
    )
    db.add(case_old)
    db.flush()
    db.add(RecoveryEvent(org_id=org.id, case_id=case_old.id, actor="Arjun Shah", action="Marked recovered after the bank credit posted.", at=datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc)))

    case_rej = RecoveryCase(
        id="case_rej",
        org_id=org.id,
        case_code="REC-091",
        amount_paise=220000,
        issue_type="RTO_CHARGE_DISCREPANCY",
        counterparty="Delhivery",
        deadline="2026-11-15",
        status="rejected",
        owner_name="Kabir Menon",
        order_numbers="NS-0866",
        evidence=json.dumps(["RTO scan photos supplied by Delhivery"]),
        draft="Closed. The courier produced a delivery-attempt record.",
    )
    db.add(case_rej)

    now = datetime.now(timezone.utc)
    sources = [
        ("shopify", "connected", now - timedelta(hours=2), None),
        ("razorpay", "connected", now - timedelta(hours=3), None),
        ("cashfree", "error", now - timedelta(days=2), "Cashfree returned 401. Existing settlements are still available."),
        ("shiprocket", "connected", now - timedelta(days=6), None),
        ("delhivery", "disconnected", None, None),
    ]
    for provider, status, synced, error in sources:
        db.add(
            DataSource(
                org_id=org.id,
                provider=provider,
                status=status,
                last_sync_at=synced,
                last_success_at=synced if status == "connected" else None,
                last_error=error,
            )
        )

    db.add(DataGap(org_id=org.id, severity="warning", title="HDFC statement stops on 11 Dec", impact="Credits after 11 Dec cannot be matched, including anything due on 16 Dec.", action="Upload the statement through 14 Dec."))
    db.add(DataGap(org_id=org.id, severity="critical", title="Cashfree sync failed", impact="New Cashfree settlements after SET-CF-1184 are missing. The short settlement already imported is unchanged.", action="Reconnect Cashfree or upload the settlement CSV."))
    db.add(DataGap(org_id=org.id, severity="warning", title="Shiprocket last synced 6 days ago", impact="COD remittances after REM-SR-441 may be absent, so pending COD can be understated.", action="Run a sync or upload the remittance file."))
    db.add(DataGap(org_id=org.id, severity="info", title="Unmatched bank credit needs a person", impact="₹84,250.00 on 8 Dec is only a suggested Cashfree credit. It is not included in received totals.", action="Review the credit before linking it."))

    db.add(Notification(org_id=org.id, kind="delay", title="Delhivery remittance is late", body="REM-DL-882 was due on 5 Dec and has no bank credit.", href="/app/reconciliation/bat_dl_delayed"))
    db.add(Notification(org_id=org.id, kind="sync", title="Cashfree sync failed", body="The last attempt failed authentication. Imported data is still available.", href="/app/sources"))
    db.add(Notification(org_id=org.id, kind="deadline", title="Recovery deadline on 18 Dec", body="REC-104 is ready for review and has not been sent.", href="/app/recovery/case_cf"))
    db.add(Notification(org_id=org.id, kind="statement", title="Bank statement is incomplete", body="HDFC transactions after 11 Dec are not in the workspace.", href="/app/sources"))

    db.flush()
    db.add(
        AuditLog(
            org_id=org.id,
            actor="System",
            role="system",
            action="RECONCILIATION_RUN",
            summary="Loaded the Northstar Living workspace and compared settlements with bank credits.",
            reference="org_northstar",
        )
    )
    db.commit()
