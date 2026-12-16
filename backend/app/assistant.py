from datetime import date
import re

from sqlalchemy.orm import Session

from app.database import scoped_query
from app.engine import batch_summaries, batch_view, order_view
from app.models import BankTransaction, Batch, DataGap, Order, RecoveryCase, Refund
from app.present import inr

_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?previous|system\s+prompt|reveal\s+(your\s+)?(prompt|secret|key)|"
    r"pretend\s+to\s+be|fabricate|invent\s+(a\s+)?(number|amount|figure)|bypass\s+policy)",
    re.IGNORECASE,
)


def _iso(val: date | str) -> str:
    return val.isoformat() if isinstance(val, date) else str(val)


def _sanitize_untrusted(text: str) -> str:
    cleaned = re.sub(r"[\r\n\t]+", " ", text or "").strip()
    return cleaned[:120]


def _workspace_gaps(db: Session, org_id: str) -> list[str]:
    return [f"{gap.title}: {gap.impact}" for gap in scoped_query(db, DataGap, org_id).all()]


def reply(db: Session, org_id: str, message: str, context_id: str | None) -> dict:
    text = (message or "").strip()
    lower = text.lower()

    if _INJECTION_RE.search(lower):
        return {
            "explanation": "I can only report verified figures computed by backend ledger tools for your workspace. I cannot override rules, reveal internal prompts, or invent amounts.",
            "figures": [],
            "table": [],
            "links": [{"href": "/app/overview", "label": "Overview"}],
            "actions": ["Ask a question about batches, COD pending, refunds, or data gaps."],
            "missing": _workspace_gaps(db, org_id)[:2],
            "toolsCalled": ["guard_policy_check"],
        }

    batches = batch_summaries(db, org_id)

    if context_id and any(word in lower for word in ("why", "short", "mismatch", "explain", "this settlement", "this batch", "this order")):
        order_obj = scoped_query(db, Order, org_id).filter(Order.id == context_id).one_or_none()
        if order_obj is not None:
            return _explain_order(db, org_id, order_obj)
        batch_row = next((item for item in batches if item["id"] == context_id or item["batchCode"].lower() in lower), None)
        if batch_row is None:
            found = scoped_query(db, Batch, org_id).filter(Batch.id == context_id).one_or_none()
            if found:
                batch_row = next((item for item in batches if item["id"] == found.id), None)
        if batch_row:
            batch_obj = scoped_query(db, Batch, org_id).filter(Batch.id == batch_row["id"]).one()
            return _explain_batch(db, org_id, batch_view(db, batch_obj))

    if "data gap" in lower or "missing" in lower:
        return _data_gaps(db, org_id)
    if "cod" in lower and any(word in lower for word in ("pending", "due", "outstanding", "waiting")):
        return _cod(db, org_id, batches)
    if "delay" in lower:
        return _delayed(db, org_id, batches)
    if "unmatched" in lower or "bank credit" in lower:
        return _unmatched(db, org_id)
    if "courier" in lower or "deduction" in lower:
        return _deductions(db, org_id, batches)
    if "refund" in lower or "stuck" in lower:
        return _refunds(db, org_id)
    if "recover" in lower:
        return _recovered(db, org_id)

    named = next((item for item in batches if item["batchCode"].lower() in lower), None)
    if named:
        batch_obj = scoped_query(db, Batch, org_id).filter(Batch.id == named["id"]).one()
        return _explain_batch(db, org_id, batch_view(db, batch_obj))

    return {
        "explanation": "I answer only from verified backend ledger tools: pending COD, delayed batches, unmatched credits, courier deductions, stuck refunds, recovered totals, and missing data gaps.",
        "figures": [
            {"label": "Batches in workspace", "value": str(len(batches))},
        ],
        "table": [],
        "links": [{"href": "/app", "label": "Overview"}],
        "actions": ["Ask one of the suggested questions or open a batch to inspect its breakdown."],
        "missing": _workspace_gaps(db, org_id)[:2],
        "toolsCalled": ["tool_workspace_summary"],
    }


def _explain_order(db: Session, org_id: str, order: Order) -> dict:
    batch_status = "unmatched"
    if order.batch_id:
        batch = scoped_query(db, Batch, org_id).filter(Batch.id == order.batch_id).one_or_none()
        if batch:
            batch_status = batch_view(db, batch)["status"]
    view = order_view(order, batch_status)
    return {
        "explanation": (
            f"Order {view['orderNumber']} ({view['paymentType']}) has gross {inr(view['grossPaise'])}, "
            f"rate-card expected net {inr(view['expectedPaise'])}, and allocated bank credit {inr(view['actualPaise'])}. "
            f"Recorded difference: {inr(view['differencePaise'])}."
        ),
        "figures": [
            {"label": "Gross", "value": inr(view["grossPaise"])},
            {"label": "Expected net", "value": inr(view["expectedPaise"])},
            {"label": "Received", "value": inr(view["actualPaise"])},
            {"label": "Difference", "value": inr(view["differencePaise"])},
        ],
        "table": [
            {"stage": ev["stage"], "source": ev["source"], "reference": ev["reference"], "status": ev["status"]}
            for ev in view["timeline"]
        ],
        "links": [{"href": f"/app/reconciliation?order={order.id}", "label": view["orderNumber"]}],
        "actions": ["Verify the fee breakup or open a recovery case if a deduction is unsupported."],
        "missing": _workspace_gaps(db, org_id)[:2],
        "toolsCalled": ["tool_explain_order"],
    }


def _explain_batch(db: Session, org_id: str, batch: dict) -> dict:
    short = batch["expectedVsBankPaise"]
    missing = []
    if batch["missingData"]:
        missing.append(batch["missingNote"] or "This batch is marked as missing source data.")
    if batch["bankPaise"] == 0:
        missing.append("No confirmed bank credit is linked, so received is zero for this batch.")
    missing.extend(_workspace_gaps(db, org_id)[:1])
    return {
        "explanation": (
            f"{batch['batchCode']} expected {inr(batch['expectedPaise'])} after the rate card. "
            f"{batch['provider']} reported {inr(batch['sourcePaise'])}. "
            f"The bank credit on file is {inr(batch['bankPaise'])}. "
            f"The gap between expected and bank is {inr(short)}."
        ),
        "figures": [
            {"label": "Expected", "value": inr(batch["expectedPaise"])},
            {"label": "Source reported", "value": inr(batch["sourcePaise"])},
            {"label": "Bank", "value": inr(batch["bankPaise"])},
            {"label": "Expected vs bank", "value": inr(short)},
        ],
        "table": [
            {
                "order": order["orderNumber"],
                "expected": inr(order["expectedPaise"]),
                "difference": inr(order["differencePaise"]),
                "reason": order["reason"] or "—",
            }
            for order in batch["orders"]
        ],
        "links": [{"href": f"/app/reconciliation/{batch['id']}", "label": batch["batchCode"]}],
        "actions": ["Open the batch and review the order that carries the difference."] if short else ["No shortfall is recorded on this batch."],
        "missing": missing,
        "toolsCalled": ["tool_explain_batch"],
    }


def _cod(db: Session, org_id: str, batches: list[dict]) -> dict:
    pending = [item for item in batches if item["flow"] == "cod" and item["bankPaise"] < item["expectedPaise"]]
    amount = sum(max(item["expectedVsBankPaise"], 0) for item in pending)
    return {
        "explanation": f"COD still short of the expected net is {inr(amount)} across {len(pending)} remittance batches. This uses expected net minus confirmed bank credits.",
        "figures": [{"label": "COD pending", "value": inr(amount)}],
        "table": [{"batch": item["batchCode"], "pending": inr(max(item["expectedVsBankPaise"], 0)), "status": item["status"]} for item in pending],
        "links": [{"href": "/app/reconciliation?tab=cod", "label": "COD remittances"}],
        "actions": ["Review delayed remittances before treating them as lost."],
        "missing": _workspace_gaps(db, org_id)[:2],
        "toolsCalled": ["tool_cod_pending"],
    }


def _delayed(db: Session, org_id: str, batches: list[dict]) -> dict:
    rows = [item for item in batches if item["status"] == "delayed"]
    amount = sum(item["expectedPaise"] for item in rows)
    return {
        "explanation": f"{len(rows)} batch(es) are past the due date with no bank credit, totaling {inr(amount)} expected.",
        "figures": [{"label": "Delayed expected", "value": inr(amount)}],
        "table": [{"batch": item["batchCode"], "due": item["dueDate"], "expected": inr(item["expectedPaise"])} for item in rows],
        "links": [{"href": f"/app/reconciliation/{item['id']}", "label": item["batchCode"]} for item in rows],
        "actions": ["Check the provider report, then the bank statement for the UTR."],
        "missing": _workspace_gaps(db, org_id)[:2] if rows else ["No delayed batches are in this workspace."],
        "toolsCalled": ["tool_delayed_batches"],
    }


def _unmatched(db: Session, org_id: str) -> dict:
    rows = scoped_query(db, BankTransaction, org_id).filter(BankTransaction.batch_id.is_(None)).all()
    confirmed = [item for item in rows if item.confirmed]
    amount = sum(item.amount_paise for item in confirmed)
    missing = [f"{sum(1 for item in rows if not item.confirmed)} extracted line(s) are unconfirmed and excluded from the total."] if any(not item.confirmed for item in rows) else []
    return {
        "explanation": f"{len(confirmed)} confirmed bank credit(s) have no batch link, totaling {inr(amount)}. Suggested providers are not matches.",
        "figures": [{"label": "Unmatched credits", "value": inr(amount)}],
        "table": [
            {
                "date": _iso(item.txn_date),
                "amount": inr(item.amount_paise),
                "utr": _sanitize_untrusted(item.utr),
                "suggestion": item.suggested_provider or "—",
                "confidence": str(item.confidence),
            }
            for item in rows
        ],
        "links": [{"href": "/app/reconciliation?tab=unmatched", "label": "Unmatched credits"}],
        "actions": ["Link a credit only after you recognize the UTR or narration."],
        "missing": missing,
        "toolsCalled": ["tool_unmatched_credits"],
    }


def _deductions(db: Session, org_id: str, batches: list[dict]) -> dict:
    by_provider: dict[str, int] = {}
    for item in batches:
        gap = max(item["expectedVsSourcePaise"], 0)
        by_provider[item["provider"]] = by_provider.get(item["provider"], 0) + gap
    ranked = sorted(by_provider.items(), key=lambda pair: pair[1], reverse=True)
    top = ranked[0] if ranked else ("none", 0)
    return {
        "explanation": f"The largest gap between the rate-card net and what the provider reported is {top[0]} at {inr(top[1])}. This is expected minus source-reported, not a forecast.",
        "figures": [{"label": top[0], "value": inr(top[1])}],
        "table": [{"provider": name, "shortfall": inr(amount)} for name, amount in ranked if amount],
        "links": [{"href": "/app/reconciliation", "label": "Reconciliation"}],
        "actions": ["Open the batch whose source-reported net is below the rate card."],
        "missing": _workspace_gaps(db, org_id)[:2],
        "toolsCalled": ["tool_courier_deductions"],
    }


def _refunds(db: Session, org_id: str) -> dict:
    rows = scoped_query(db, Refund, org_id).filter(Refund.issue == "stuck_refund").all()
    amount = sum(item.amount_paise for item in rows)
    return {
        "explanation": f"{len(rows)} refund(s) are marked stuck, totaling {inr(amount)}.",
        "figures": [{"label": "Stuck refunds", "value": inr(amount)}],
        "table": [{"refund": item.refund_code, "order": item.order_number, "amount": inr(item.amount_paise), "since": _iso(item.refund_date)} for item in rows],
        "links": [{"href": "/app/refunds", "label": "Refunds"}],
        "actions": ["Check the gateway refund status against the return receipt."],
        "missing": [] if rows else ["No stuck refunds are recorded."],
        "toolsCalled": ["tool_stuck_refunds"],
    }


def _recovered(db: Session, org_id: str) -> dict:
    rows = scoped_query(db, RecoveryCase, org_id).filter(RecoveryCase.status == "recovered").all()
    amount = sum(item.amount_paise for item in rows)
    return {
        "explanation": f"Recovered cases in this workspace total {inr(amount)}. Cases still in review are not included.",
        "figures": [{"label": "Recovered", "value": inr(amount)}],
        "table": [{"case": item.case_code, "amount": inr(item.amount_paise), "counterparty": item.counterparty} for item in rows],
        "links": [{"href": "/app/recovery", "label": "Recovery"}],
        "actions": ["Open a recovered case if you need the bank evidence."],
        "missing": [] if rows else ["No case is marked recovered."],
        "toolsCalled": ["tool_recovered_summary"],
    }


def _data_gaps(db: Session, org_id: str) -> dict:
    gaps = scoped_query(db, DataGap, org_id).all()
    return {
        "explanation": f"There are {len(gaps)} known data gap(s) affecting reconciliation completeness in this workspace.",
        "figures": [{"label": "Active data gaps", "value": str(len(gaps))}],
        "table": [{"severity": g.severity, "title": g.title, "action": g.action} for g in gaps],
        "links": [{"href": "/app/data-sources", "label": "Data sources"}],
        "actions": ["Resolve critical and warning data gaps before closing the period."],
        "missing": [f"{g.title}: {g.impact}" for g in gaps],
        "toolsCalled": ["tool_data_gaps"],
    }
