"""Multi-tier deterministic matching engine and data-gap detector.

Tiers:
1. EXACT_UTR_AND_BATCH_ID: exact normalized UTR or batch_code in narration.
2. PROVIDER_ALIAS_NORMALIZED: provider keyword + exact amount match (including split credits).
3. COMPOSITE_AMOUNT_DATE_WINDOW: amount within +/- Rs.1 and txn_date within [batch_date, due_date + 5d].

Ambiguous or low-confidence candidates are NEVER auto-confirmed; they stay in the review queue.
"""

from datetime import date, datetime, timedelta, timezone
import re

from sqlalchemy.orm import Session

from app.database import scoped_query
from app.models import BankTransaction, Batch, DataGap, DataSource, Notification, Order, RateCard, RecoveryCase, RecoveryEvent, Refund
from app.present import inr


def _norm(value: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())


def _txn_day(txn: BankTransaction) -> date:
    return txn.txn_date if isinstance(txn.txn_date, date) else date.fromisoformat(str(txn.txn_date))


def _batch_days(batch: Batch) -> tuple[date, date]:
    b_day = batch.batch_date if isinstance(batch.batch_date, date) else date.fromisoformat(str(batch.batch_date))
    d_day = batch.due_date if isinstance(batch.due_date, date) else date.fromisoformat(str(batch.due_date))
    return b_day, d_day


def run_matching_tiers(db: Session, org_id: str) -> dict:
    """Evaluate unlinked bank credits against batches across matching tiers."""
    batches = scoped_query(db, Batch, org_id).all()
    unlinked = (
        scoped_query(db, BankTransaction, org_id)
        .filter(BankTransaction.batch_id.is_(None), BankTransaction.direction == "credit")
        .all()
    )
    auto_linked = 0
    candidates = 0

    for txn in unlinked:
        if txn.review_status == "rejected_candidate":
            continue
        txn_utr = _norm(txn.utr)
        desc_norm = _norm(txn.description)
        t_day = _txn_day(txn)

        # Tier 1: Exact UTR or exact batch code in description
        tier1_hits = []
        for batch in batches:
            b_utr = _norm(batch.utr)
            b_code = _norm(batch.batch_code)
            if (txn_utr and b_utr and txn_utr == b_utr) or (b_code and b_code in desc_norm):
                tier1_hits.append(batch)

        if len(tier1_hits) == 1:
            batch = tier1_hits[0]
            txn.suggested_provider = batch.provider
            txn.match_rule = "EXACT_UTR_AND_BATCH_ID"
            txn.confidence = 100 if txn.confirmed else 95
            if txn.confirmed:
                txn.batch_id = batch.id
                txn.review_status = "matched"
                auto_linked += 1
            else:
                txn.review_status = "candidate_match"
                candidates += 1
            continue

        # Tier 2: Provider alias in narration + exact amount match
        tier2_hits = []
        for batch in batches:
            prov = _norm(batch.provider)
            if prov and prov in desc_norm and batch.source_net_paise > 0 and txn.amount_paise == batch.source_net_paise:
                tier2_hits.append(batch)

        if len(tier2_hits) == 1:
            batch = tier2_hits[0]
            txn.suggested_provider = batch.provider
            txn.match_rule = "PROVIDER_ALIAS_NORMALIZED"
            txn.confidence = 88
            txn.review_status = "candidate_match"
            candidates += 1
            continue

        # Tier 3: Composite amount (+-100 paise) and settlement date window
        tier3_hits = []
        for batch in batches:
            if batch.source_net_paise <= 0:
                continue
            b_day, d_day = _batch_days(batch)
            if abs(txn.amount_paise - batch.source_net_paise) <= 100 and (b_day <= t_day <= d_day + timedelta(days=5)):
                tier3_hits.append(batch)

        if len(tier3_hits) == 1:
            batch = tier3_hits[0]
            txn.suggested_provider = batch.provider
            txn.match_rule = "COMPOSITE_AMOUNT_DATE_WINDOW"
            txn.confidence = 65
            txn.review_status = "candidate_match"
            candidates += 1
        elif len(tier3_hits) > 1:
            # Ambiguous multi-candidate match: never auto-confirm or pick arbitrarily
            txn.suggested_provider = tier3_hits[0].provider
            txn.match_rule = "COMPOSITE_AMOUNT_DATE_WINDOW"
            txn.confidence = 45
            txn.review_status = "needs_review"
            candidates += 1

    db.commit()
    return {"autoLinked": auto_linked, "candidates": candidates}


def detect_data_gaps(db: Session, org_id: str) -> list[DataGap]:
    """Recompute deterministic data-gap warnings for an organization."""
    existing_auto = (
        scoped_query(db, DataGap, org_id)
        .filter(DataGap.id.like("gap_auto_%"))
        .all()
    )
    for item in existing_auto:
        db.delete(item)
    db.flush()

    gaps: list[DataGap] = []

    # 1. Missing rate cards for active order/batch providers
    rate_providers = {row[0] for row in scoped_query(db, RateCard, org_id).with_entities(RateCard.provider).all()}
    used_providers: set[str] = set()
    for order in scoped_query(db, Order, org_id).all():
        target = order.provider if order.payment_type == "prepaid" else (order.courier or order.provider)
        if target and target != "manual":
            used_providers.add(target)
    for batch in scoped_query(db, Batch, org_id).all():
        if batch.provider and batch.provider != "manual":
            used_providers.add(batch.provider)

    for provider in sorted(used_providers - rate_providers):
        gap = DataGap(
            id=f"gap_auto_rc_{org_id[-6:]}_{provider[:12]}",
            org_id=org_id,
            severity="warning",
            title=f"No rate card configured for {provider}",
            impact=f"Expected gateway/courier fees for {provider} cannot be verified; gross amounts are used without fee deductions.",
            action=f"Add a rate card for {provider} in Settings to enable fee and net verification.",
        )
        db.add(gap)
        gaps.append(gap)

    # 2. Unconfirmed imported bank lines excluded from totals
    unconfirmed = (
        scoped_query(db, BankTransaction, org_id)
        .filter(BankTransaction.confirmed.is_(False))
        .count()
    )
    if unconfirmed > 0:
        gap = DataGap(
            id=f"gap_auto_bnk_{org_id[-6:]}",
            org_id=org_id,
            severity="info",
            title=f"{unconfirmed} bank statement row(s) pending human review",
            impact="Imported CSV/PDF bank lines are excluded from received totals until confirmed in Match review.",
            action="Open Match review to confirm or reject extracted bank rows.",
        )
        db.add(gap)
        gaps.append(gap)

    # 3. Stale or errored provider syncs
    now = datetime.now(timezone.utc)
    for src in scoped_query(db, DataSource, org_id).all():
        if src.status == "error":
            gap = DataGap(
                id=f"gap_auto_err_{org_id[-6:]}_{src.provider[:10]}",
                org_id=org_id,
                severity="critical",
                title=f"{src.provider.title()} sync failed",
                impact=src.last_error or "Recent records may be missing from reconciliation.",
                action=f"Reconnect {src.provider.title()} or upload its CSV export.",
            )
            db.add(gap)
            gaps.append(gap)
        elif src.status == "connected" and src.last_sync_at:
            last = src.last_sync_at if src.last_sync_at.tzinfo else src.last_sync_at.replace(tzinfo=timezone.utc)
            if (now - last) > timedelta(days=3):
                gap = DataGap(
                    id=f"gap_auto_stl_{org_id[-6:]}_{src.provider[:10]}",
                    org_id=org_id,
                    severity="warning",
                    title=f"{src.provider.title()} sync is stale",
                    impact="Last sync is more than 3 days old; recent settlements or remittances may be absent.",
                    action=f"Run a sync or upload the latest {src.provider.title()} report.",
                )
                db.add(gap)
                gaps.append(gap)

    db.commit()
    return gaps


def detect_refund_anomalies(db: Session, org_id: str) -> int:
    """Deterministically flag duplicate, stuck, mismatched, and unreturned refunds."""
    refunds = scoped_query(db, Refund, org_id).all()
    if not refunds:
        return 0
    by_order: dict[str, list[Refund]] = {}
    for row in refunds:
        by_order.setdefault(row.order_number, []).append(row)

    today = date.today()
    flagged = 0
    for row in refunds:
        if row.issue:
            flagged += 1
            continue
        r_date = row.refund_date if isinstance(row.refund_date, date) else date.fromisoformat(str(row.refund_date))
        siblings = by_order.get(row.order_number, [])
        if len(siblings) > 1 and siblings[0].id != row.id:
            row.issue = "duplicate_refund"
            row.note = row.note or "Multiple refunds recorded for the same order number."
        elif row.expected_paise and row.amount_paise != row.expected_paise:
            row.issue = "amount_mismatch"
            row.note = row.note or f"Refunded {inr(row.amount_paise)} vs expected {inr(row.expected_paise)}."
        elif row.payment_status == "pending" and (today - r_date).days >= 5:
            row.issue = "stuck_refund"
            row.note = row.note or "Refund has remained pending for 5+ days."
        elif row.payment_status == "completed" and row.return_status in {"not_received", "missing", "none"}:
            row.issue = "refund_without_return"
            row.note = row.note or "Refund completed without a confirmed return scan."
        elif row.payment_type == "cod" and row.return_status == "received" and "fee" in (row.note or "").lower():
            row.issue = "fee_not_reversed"
        if row.issue:
            flagged += 1
    db.commit()
    return flagged


def sync_recovery_cases_from_discrepancies(db: Session, org_id: str) -> int:
    """Idempotently create recovery cases and notifications for confirmed/delayed batch gaps."""
    from app.engine import batch_summaries

    summaries = batch_summaries(db, org_id)
    existing_batch_ids = {
        row[0]
        for row in scoped_query(db, RecoveryCase, org_id)
        .with_entities(RecoveryCase.batch_id)
        .filter(RecoveryCase.batch_id.isnot(None))
        .all()
    }
    created = 0
    for item in summaries:
        if item["status"] not in {"confirmed_discrepancy", "partly_matched", "delayed"}:
            continue
        gap_paise = max(item["expectedVsBankPaise"], 0)
        if gap_paise <= 0 or item["id"] in existing_batch_ids:
            continue
        orders = scoped_query(db, Order, org_id).filter(Order.batch_id == item["id"]).all()
        order_nums = ", ".join(o.order_number for o in orders[:10])
        case_code = f"REC-{item['batchCode'][-4:].upper()}"
        if scoped_query(db, RecoveryCase, org_id).filter(RecoveryCase.case_code == case_code).first():
            case_code = f"REC-{item['id'][-4:].upper()}"
        evidence = [
            f"Batch {item['batchCode']} ({item['provider']})",
            f"Expected {inr(item['expectedPaise'])}, source reported {inr(item['sourcePaise'])}, bank received {inr(item['bankPaise'])}",
            f"UTR: {item['utr'] or 'Not recorded'}",
            f"Orders: {order_nums or 'See batch detail'}",
        ]
        draft = (
            f"Hello {item['provider'].title()} support,\n\n"
            f"Batch {item['batchCode']} has an open variance of {inr(gap_paise)} "
            f"(expected {inr(item['expectedPaise'])}, bank received {inr(item['bankPaise'])}). "
            f"Please review the attached order and UTR evidence.\n"
        )
        case = RecoveryCase(
            org_id=org_id,
            case_code=case_code,
            batch_id=item["id"],
            amount_paise=gap_paise,
            issue_type=item["reason"] or "UNKNOWN",
            counterparty=item["provider"].title(),
            deadline=date.today() + timedelta(days=7),
            status="found",
            owner_name="Unassigned",
            order_numbers=order_nums,
            evidence=f'["' + '", "'.join(e.replace('"', "'") for e in evidence) + '"]',
            draft=draft,
        )
        db.add(case)
        db.flush()
        db.add(
            RecoveryEvent(
                org_id=org_id,
                case_id=case.id,
                actor="Reconciliation Engine",
                action=f"Auto-opened from batch {item['batchCode']} ({inr(gap_paise)} variance).",
            )
        )
        notif_title = f"{item['provider'].title()} discrepancy on {item['batchCode']}"
        if not scoped_query(db, Notification, org_id).filter(Notification.title == notif_title).first():
            db.add(
                Notification(
                    org_id=org_id,
                    kind="delay" if item["status"] == "delayed" else "discrepancy",
                    title=notif_title,
                    body=f"Detected {inr(gap_paise)} gap on {item['batchCode']}. Open Recovery or Batch detail to review.",
                    href=f"/app/reconciliation/{item['id']}",
                )
            )
        existing_batch_ids.add(item["id"])
        created += 1
    db.commit()
    return created
