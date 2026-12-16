from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Overview"])


@router.get("/overview")
def overview(start: str | None = None, end: str | None = None, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    begin, finish = _parse_range(start, end)
    begin_date = date.fromisoformat(begin)
    finish_date = date.fromisoformat(finish)
    span = finish_date - begin_date
    prev_end = begin_date - timedelta(days=1)
    prev_start = prev_end - span
    all_rows = _batch_rows(db, ctx.org.id)
    rows = [row for row in all_rows if begin <= row["batchDate"] <= finish]
    previous = [row for row in all_rows if prev_start.isoformat() <= row["batchDate"] <= prev_end.isoformat()]

    def totals(items: list[dict]) -> dict:
        expected = sum(item["expectedPaise"] for item in items)
        received = sum(item["bankPaise"] for item in items)
        pending = sum(item["expectedPaise"] for item in items if item["status"] in {"not_yet_due", "waiting_missing_data"})
        attention = sum(max(item["expectedVsBankPaise"], 0) for item in items if item["status"] in {"delayed", "confirmed_discrepancy", "partly_matched", "under_review"})
        return {"expected": expected, "received": received, "pending": pending, "attention": attention}

    current = totals(rows)
    prior = totals(previous)
    unmatched = (
        scoped_query(db, BankTransaction, ctx.org.id)
        .filter(
            BankTransaction.batch_id.is_(None),
            BankTransaction.confirmed.is_(True),
            BankTransaction.txn_date >= begin_date,
            BankTransaction.txn_date <= finish_date,
        )
        .all()
    )
    unmatched_paise = sum(item.amount_paise for item in unmatched)
    current["attention"] += unmatched_paise

    def flow_slice(flow: str) -> dict:
        picked = [item for item in rows if item["flow"] == flow]
        return {
            "expectedPaise": sum(item["expectedPaise"] for item in picked),
            "bankPaise": sum(item["bankPaise"] for item in picked),
            "pendingPaise": sum(item["expectedPaise"] for item in picked if item["status"] in {"not_yet_due", "delayed", "waiting_missing_data"} and item["bankPaise"] == 0),
            "discrepancyPaise": sum(max(item["expectedVsBankPaise"], 0) for item in picked if item["status"] in {"confirmed_discrepancy", "partly_matched"}),
            "batches": len(picked),
        }

    orders = (
        scoped_query(db, Order, ctx.org.id)
        .filter(Order.order_date >= begin_date, Order.order_date <= finish_date)
        .all()
    )
    gross = sum(item.gross_paise for item in orders)
    cases = scoped_query(db, RecoveryCase, ctx.org.id).all()

    def case_sum(*statuses: str) -> int:
        return sum(item.amount_paise for item in cases if item.status in statuses)

    issues = []
    for row in sorted(rows, key=lambda item: item["expectedVsBankPaise"], reverse=True):
        if row["status"] in {"fully_matched", "not_yet_due", "legitimate_variance"}:
            continue
        issues.append(
            {
                "id": row["id"],
                "type": row["reason"] or row["status"],
                "amountPaise": max(row["expectedVsBankPaise"], 0) or row["expectedPaise"],
                "provider": row["provider"],
                "date": row["batchDate"],
                "status": row["status"],
                "href": f"/app/reconciliation/{row['id']}",
            }
        )
    for item in unmatched:
        issues.append(
            {
                "id": item.id,
                "type": "UNMATCHED_BANK_CREDIT",
                "amountPaise": item.amount_paise,
                "provider": item.suggested_provider or "bank",
                "date": iso_date(item.txn_date),
                "status": "under_review",
                "href": "/app/reconciliation?tab=unmatched",
            }
        )

    alerts = [
        {"title": gap.title, "body": gap.impact, "severity": gap.severity}
        for gap in scoped_query(db, DataGap, ctx.org.id).all()
    ]
    trend_map: dict[str, int] = {}
    for row in rows:
        batch_day = date.fromisoformat(row["batchDate"])
        week = batch_day - timedelta(days=batch_day.weekday())
        key = week.isoformat()
        if row["status"] in {"delayed", "confirmed_discrepancy", "partly_matched"}:
            trend_map[key] = trend_map.get(key, 0) + max(row["expectedVsBankPaise"], 0)
        else:
            trend_map.setdefault(key, 0)
    for item in unmatched:
        txn_day = item.txn_date if isinstance(item.txn_date, date) else date.fromisoformat(str(item.txn_date))
        week = txn_day - timedelta(days=txn_day.weekday())
        key = week.isoformat()
        trend_map[key] = trend_map.get(key, 0) + item.amount_paise

    return {
        "range": {"start": begin, "end": finish},
        "cards": {
            "expected": {"paise": current["expected"], "deltaPaise": current["expected"] - prior["expected"], "hint": "Net we should receive after the active rate card."},
            "received": {"paise": current["received"], "deltaPaise": current["received"] - prior["received"], "hint": "Confirmed credits linked to a batch."},
            "pending": {"paise": current["pending"], "deltaPaise": current["pending"] - prior["pending"], "hint": "Reported, and not yet due or blocked on missing data."},
            "attention": {"paise": current["attention"], "deltaPaise": current["attention"] - prior["attention"], "hint": "Late, short, or unidentified. Unmatched credits are included."},
        },
        "flow": [
            {"stage": "Orders", "paise": gross},
            {"stage": "Collections", "paise": gross},
            {"stage": "Settled", "paise": sum(item["sourcePaise"] for item in rows)},
            {"stage": "In bank", "paise": current["received"]},
        ],
        "cod": flow_slice("cod"),
        "prepaid": flow_slice("prepaid"),
        "recovery": {
            "foundPaise": case_sum("found", "ready_for_review"),
            "claimedPaise": case_sum("approved", "submitted", "awaiting_response"),
            "recoveredPaise": case_sum("recovered"),
            "rejectedPaise": case_sum("rejected", "written_off"),
        },
        "issues": issues[:5],
        "alerts": alerts,
        "trend": [{"week": key, "attentionPaise": trend_map[key]} for key in sorted(trend_map)],
        "orderCount": len(orders),
    }
