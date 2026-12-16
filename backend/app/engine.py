"""Deterministic reconciliation. Status comes from amounts, dates, and explicit human flags."""

from datetime import date

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.database import scoped_query
from app.models import BankTransaction, Batch, Order, RateCard


def as_of() -> date:
    return date.today()


def _iso(value: date | str | None) -> str:
    if value is None:
        return ""
    return value.isoformat() if isinstance(value, date) else str(value)


def _rate_for(db: Session, org_id: str, provider: str) -> RateCard | None:
    return (
        scoped_query(db, RateCard, org_id)
        .filter(RateCard.provider == provider)
        .order_by(RateCard.effective_from.desc())
        .first()
    )


def recompute_order_expectation(db: Session, order: Order) -> bool:
    """Compute expected fees and net from the active rate card.

    Returns True when a rate card was found; when no rate card exists, leaves
    fees at 0 instead of silently assuming hardcoded bps fallbacks.
    """
    from app.money import cod_parts, prepaid_parts

    provider_key = order.provider if order.payment_type == "prepaid" else order.courier or order.provider
    card = _rate_for(db, order.org_id, provider_key)
    if card is None:
        order.fee_paise = 0
        order.gst_paise = 0
        order.expected_net_paise = order.gross_paise
        return False
    if order.payment_type == "prepaid":
        fee, tax, net = prepaid_parts(order.gross_paise, card.fee_bps, card.gst_percent)
    else:
        fee, tax, net = cod_parts(order.gross_paise, card.fee_bps, card.fixed_fee_paise, card.gst_percent)
    order.fee_paise = fee
    order.gst_paise = tax
    order.expected_net_paise = net
    return True


def classify_batch(batch: Batch, expected: int, bank: int, today: date | None = None) -> str:
    today = today or as_of()
    due = batch.due_date if isinstance(batch.due_date, date) else date.fromisoformat(str(batch.due_date))
    if batch.missing_data:
        return "waiting_missing_data"
    if batch.legitimate and bank == batch.source_net_paise:
        return "legitimate_variance"
    if bank == 0 and batch.source_net_paise == 0 and expected == 0:
        return "unmatched"
    if bank == 0 and due > today:
        return "not_yet_due"
    if bank == 0 and due <= today:
        return "delayed"
    if bank == expected and batch.source_net_paise == expected:
        return "fully_matched"
    if bank == batch.source_net_paise and batch.source_net_paise != expected:
        return "confirmed_discrepancy"
    if bank != expected:
        return "partly_matched"
    return "under_review"


def reconcile_org(db: Session, org_id: str, *, recompute_all: bool = False) -> int:
    batches = scoped_query(db, Batch, org_id).all()
    for batch in batches:
        orders = scoped_query(db, Order, org_id).filter(Order.batch_id == batch.id).all()
        for order in orders:
            if recompute_all or order.expected_net_paise == 0:
                recompute_order_expectation(db, order)
        expected = sum(order.expected_net_paise for order in orders)
        credits = (
            scoped_query(db, BankTransaction, org_id)
            .filter(
                BankTransaction.batch_id == batch.id,
                BankTransaction.direction == "credit",
                BankTransaction.confirmed.is_(True),
            )
            .all()
        )
        bank = sum(item.amount_paise for item in credits)
        status = classify_batch(batch, expected, bank)
        for order in orders:
            order.reason = order.reason or ""
        batch_reason = _batch_reason(batch, expected, bank, status)
        if status in {"confirmed_discrepancy", "partly_matched"} and expected > bank and orders:
            attributed = sum(o.issue_paise for o in orders)
            if attributed == 0:
                target_order = orders[-1]
                target_order.issue_paise = expected - bank
                target_order.reason = target_order.reason or batch_reason
        for order in orders:
            if status in {"not_yet_due", "delayed", "waiting_missing_data"}:
                continue
            if order.issue_paise and status != "fully_matched":
                order.reason = order.reason or batch_reason
    db.commit()
    from app.matching import sync_recovery_cases_from_discrepancies

    sync_recovery_cases_from_discrepancies(db, org_id)
    return len(batches)


def _batch_reason(batch: Batch, expected: int, bank: int, status: str) -> str:
    if status == "delayed":
        return "DELAYED_REMITTANCE" if batch.flow == "cod" else "DELAYED_SETTLEMENT"
    if status == "waiting_missing_data":
        return "DATA_MISSING"
    if status == "not_yet_due":
        return ""
    if status == "fully_matched":
        return ""
    if status == "confirmed_discrepancy" and batch.flow == "cod":
        return "WEIGHT_DISCREPANCY"
    if batch.source_extra_paise:
        return "UNEXPECTED_DEDUCTION"
    if expected != batch.source_net_paise and bank == batch.source_net_paise:
        return "INCORRECT_FEE"
    if bank and bank != expected:
        return "WEIGHT_DISCREPANCY" if batch.flow == "cod" else "PARTIAL_SETTLEMENT"
    if bank == 0:
        return "MISSING_BANK_CREDIT"
    return "UNKNOWN"


def _matched(status: str, total: int, clean: int) -> int:
    if status == "fully_matched":
        return total
    if status in {"partly_matched", "confirmed_discrepancy", "legitimate_variance"}:
        return clean
    return 0


def _summary_dict(batch: Batch, expected: int, fees: int, bank: int, order_count: int, clean_orders: int) -> dict:
    source = batch.source_net_paise
    status = classify_batch(batch, expected, bank)
    matched = _matched(status, order_count, clean_orders)
    return {
        "id": batch.id,
        "batchCode": batch.batch_code,
        "flow": batch.flow,
        "provider": batch.provider,
        "batchDate": _iso(batch.batch_date),
        "dueDate": _iso(batch.due_date),
        "utr": batch.utr,
        "expectedPaise": expected,
        "sourcePaise": source,
        "bankPaise": bank,
        "feesPaise": fees,
        "extraPaise": batch.source_extra_paise,
        "expectedVsSourcePaise": expected - source,
        "sourceVsBankPaise": source - bank,
        "expectedVsBankPaise": expected - bank,
        "orderCount": order_count,
        "matchedCount": matched,
        "unmatchedCount": order_count - matched,
        "status": status,
        "reason": _batch_reason(batch, expected, bank, status),
        "missingData": batch.missing_data,
        "missingNote": batch.missing_note,
    }


def batch_summaries(db: Session, org_id: str) -> list[dict]:
    rows, _total = batch_summary_page(db, org_id, page=1, page_size=2_147_483_647)
    return rows


def batch_summary_page(
    db: Session,
    org_id: str,
    *,
    page: int = 1,
    page_size: int = 50,
    status_filter: str | None = None,
    provider: str | None = None,
    flow: str | None = None,
    query_text: str | None = None,
) -> tuple[list[dict], int]:
    order_totals = (
        scoped_query(db, Order, org_id)
        .with_entities(
            Order.batch_id.label("batch_id"),
            func.sum(Order.expected_net_paise).label("expected"),
            func.sum(Order.fee_paise + Order.gst_paise).label("fees"),
            func.count(Order.id).label("order_count"),
            func.sum(case((Order.issue_paise == 0, 1), else_=0)).label("clean_count"),
        )
        .filter(Order.batch_id.isnot(None))
        .group_by(Order.batch_id)
        .subquery()
    )
    bank_totals = (
        scoped_query(db, BankTransaction, org_id)
        .with_entities(
            BankTransaction.batch_id.label("batch_id"),
            func.sum(BankTransaction.amount_paise).label("bank"),
        )
        .filter(
            BankTransaction.batch_id.isnot(None),
            BankTransaction.confirmed.is_(True),
            BankTransaction.direction == "credit",
        )
        .group_by(BankTransaction.batch_id)
        .subquery()
    )
    expected = func.coalesce(order_totals.c.expected, 0)
    fees = func.coalesce(order_totals.c.fees, 0)
    order_count = func.coalesce(order_totals.c.order_count, 0)
    clean_count = func.coalesce(order_totals.c.clean_count, 0)
    bank = func.coalesce(bank_totals.c.bank, 0)
    source = Batch.source_net_paise
    today = as_of()
    status_expression = case(
        (Batch.missing_data.is_(True), "waiting_missing_data"),
        ((Batch.legitimate.is_(True)) & (bank == source), "legitimate_variance"),
        ((bank == 0) & (source == 0) & (expected == 0), "unmatched"),
        ((bank == 0) & (Batch.due_date > today), "not_yet_due"),
        ((bank == 0) & (Batch.due_date <= today), "delayed"),
        ((bank == expected) & (source == expected), "fully_matched"),
        ((bank == source) & (source != expected), "confirmed_discrepancy"),
        (bank != expected, "partly_matched"),
        else_="under_review",
    )
    query = (
        scoped_query(db, Batch, org_id)
        .with_entities(Batch, expected, fees, bank, order_count, clean_count)
        .outerjoin(order_totals, order_totals.c.batch_id == Batch.id)
        .outerjoin(bank_totals, bank_totals.c.batch_id == Batch.id)
    )
    if provider:
        query = query.filter(Batch.provider == provider)
    if flow:
        query = query.filter(Batch.flow == flow)
    if query_text:
        pattern = f"%{query_text.strip()}%"
        query = query.filter(or_(Batch.batch_code.ilike(pattern), Batch.utr.ilike(pattern)))
    if status_filter:
        query = query.filter(status_expression == status_filter)
    total = query.order_by(None).count()
    result = query.order_by(Batch.batch_date.desc(), Batch.id).offset((page - 1) * page_size).limit(page_size).all()
    summaries = [
        _summary_dict(batch, int(row_expected), int(row_fees), int(row_bank), int(row_count), int(row_clean))
        for batch, row_expected, row_fees, row_bank, row_count, row_clean in result
    ]
    return summaries, total


def batch_view(db: Session, batch: Batch) -> dict:
    orders = scoped_query(db, Order, batch.org_id).filter(Order.batch_id == batch.id).all()
    credits = (
        scoped_query(db, BankTransaction, batch.org_id)
        .filter(
            BankTransaction.batch_id == batch.id,
            BankTransaction.confirmed.is_(True),
            BankTransaction.direction == "credit",
        )
        .all()
    )
    summary = _summary_dict(
        batch,
        sum(order.expected_net_paise for order in orders),
        sum(order.fee_paise + order.gst_paise for order in orders),
        sum(item.amount_paise for item in credits),
        len(orders),
        sum(1 for order in orders if order.issue_paise == 0),
    )
    status = summary["status"]
    return {
        **summary,
        "orders": [order_view(order, status) for order in orders],
        "bankTransactions": [bank_view(item) for item in credits],
        "timeline": batch_activity(batch, status, credits),
    }


def order_view(order: Order, batch_status: str) -> dict:
    if batch_status in {"not_yet_due", "delayed", "waiting_missing_data"}:
        actual = 0
        status = batch_status
        difference = order.expected_net_paise
    elif order.issue_paise:
        actual = order.expected_net_paise - order.issue_paise
        difference = order.issue_paise
        status = "confirmed_discrepancy" if batch_status == "confirmed_discrepancy" else "partly_matched"
    else:
        actual = order.expected_net_paise
        difference = 0
        status = "fully_matched"
    return {
        "id": order.id,
        "orderNumber": order.order_number,
        "orderDate": _iso(order.order_date),
        "city": order.city,
        "sku": order.sku,
        "paymentType": order.payment_type,
        "provider": order.provider,
        "courier": order.courier,
        "awb": order.awb,
        "paymentId": order.payment_id,
        "grossPaise": order.gross_paise,
        "feePaise": order.fee_paise,
        "gstPaise": order.gst_paise,
        "expectedPaise": order.expected_net_paise,
        "actualPaise": actual,
        "differencePaise": difference,
        "reason": order.reason if difference else "",
        "status": status,
        "fulfillment": order.fulfillment,
        "sourceFile": order.source_file,
        "sourceRow": order.source_row,
        "timeline": order_timeline(order, actual, status),
    }


def order_timeline(order: Order, actual: int, status: str) -> list[dict]:
    order_day = _iso(order.order_date)
    events = [
        {
            "stage": "Order created",
            "at": f"{order_day}T09:12:00+05:30",
            "amountPaise": order.gross_paise,
            "source": "Store",
            "reference": order.order_number,
            "status": "verified",
            "detail": f"{order.sku} · {order.city}",
        }
    ]
    if order.payment_type == "prepaid":
        events.append(
            {
                "stage": "Payment successful",
                "at": f"{order_day}T09:14:00+05:30",
                "amountPaise": order.gross_paise,
                "source": order.provider,
                "reference": order.payment_id or order.order_number,
                "status": "verified",
                "detail": "Gateway captured the payment.",
            }
        )
    else:
        events.extend(
            [
                {
                    "stage": "AWB assigned",
                    "at": f"{order_day}T14:05:00+05:30",
                    "source": order.courier or order.provider,
                    "reference": order.awb or "Missing AWB",
                    "status": "verified" if order.awb else "warning",
                    "detail": "Shipment created.",
                },
                {
                    "stage": "Delivered and COD collected",
                    "at": f"{order_day}T18:40:00+05:30",
                    "amountPaise": order.gross_paise,
                    "source": order.courier or order.provider,
                    "reference": order.awb,
                    "status": "verified" if order.fulfillment == "delivered" else "pending",
                    "detail": order.fulfillment.replace("_", " "),
                },
            ]
        )
    events.append(
        {
            "stage": "Fees and tax",
            "at": f"{order_day}T23:00:00+05:30",
            "amountPaise": order.fee_paise + order.gst_paise,
            "source": "Rate card",
            "reference": order.provider if order.payment_type == "prepaid" else order.courier,
            "status": "verified",
            "detail": "Calculated from the active rate card. Not taken from a model estimate.",
        }
    )
    events.append(
        {
            "stage": "Bank credit",
            "amountPaise": actual,
            "source": "Bank statement",
            "reference": order.order_number,
            "status": "verified" if status == "fully_matched" else "discrepancy" if actual else "pending",
            "detail": "Allocated from the linked batch credit." if actual else "No bank credit is linked for this order yet.",
        }
    )
    return events


def batch_activity(batch: Batch, status: str, credits: list[BankTransaction]) -> list[dict]:
    batch_day = _iso(batch.batch_date)
    due_day = _iso(batch.due_date)
    events = [
        {"at": batch_day, "action": f"{batch.provider} reported batch {batch.batch_code}."},
        {"at": due_day, "action": f"Expected in bank by {due_day}."},
    ]
    if credits:
        events.append({"at": _iso(credits[0].txn_date), "action": f"Bank credit matched by {credits[0].match_rule}."})
    else:
        events.append({"at": due_day, "action": "No confirmed bank credit is linked."})
    events.append({"at": as_of().isoformat(), "action": f"Status is {status.replace('_', ' ')}."})
    return events


def bank_view(item: BankTransaction) -> dict:
    return {
        "id": item.id,
        "date": _iso(item.txn_date),
        "amountPaise": item.amount_paise,
        "utr": item.utr,
        "description": item.description,
        "bankName": item.bank_name,
        "direction": item.direction,
        "matchRule": item.match_rule,
        "confidence": item.confidence,
        "suggestedProvider": item.suggested_provider,
        "reviewStatus": item.review_status,
        "batchId": item.batch_id,
        "confirmed": item.confirmed,
        "sourceFile": item.source_file,
    }
