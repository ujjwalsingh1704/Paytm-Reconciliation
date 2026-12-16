from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Reconciliation"])


@router.get("/reconciliation/batches")
def list_batches(
    tab: str = "all",
    status: str | None = None,
    provider: str | None = None,
    flow: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    if tab == "prepaid" and not flow:
        flow = "prepaid"
    elif tab == "cod" and not flow:
        flow = "cod"
    elif tab == "unmatched":
        unmatched_query = scoped_query(db, BankTransaction, ctx.org.id).filter(
            BankTransaction.batch_id.is_(None),
            BankTransaction.direction == "credit",
        )
        total = unmatched_query.count()
        credits = unmatched_query.order_by(BankTransaction.txn_date.desc(), BankTransaction.id).offset((page - 1) * pageSize).limit(pageSize).all()
        return paginated_envelope([], total, page, pageSize, unmatched=[bank_view(item) for item in credits])
    rows, total = batch_summary_page(
        db,
        ctx.org.id,
        page=page,
        page_size=pageSize,
        status_filter=status,
        provider=provider,
        flow=flow,
        query_text=q,
    )
    return paginated_envelope(rows, total, page, pageSize, unmatched=[])


@router.get("/reconciliation/batches/{batch_id}")
def get_batch(batch_id: str, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    batch = get_owned_or_404(db, Batch, batch_id, ctx.org.id, "That batch is not in this workspace.")
    return batch_view(db, batch)


@router.get("/orders/{order_id}")
def get_order(order_id: str, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    order = get_owned_or_404(db, Order, order_id, ctx.org.id, "That order is not in this workspace.")
    status = "unmatched"
    if order.batch_id:
        batch = get_owned_or_404(db, Batch, order.batch_id, ctx.org.id, "That batch is not in this workspace.")
        view = batch_view(db, batch)
        match = next((item for item in view["orders"] if item["id"] == order.id), None)
        if match is not None:
            return match
        status = view["status"]
    from app.engine import order_view

    return order_view(order, status)


@router.post("/bank-transactions/{txn_id}/link")
def link_bank(txn_id: str, body: LinkIn, ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    txn = get_owned_or_404(db, BankTransaction, txn_id, ctx.org.id, "The credit or the batch is not in this workspace.")
    batch = get_owned_or_404(db, Batch, body.batchId, ctx.org.id, "The credit or the batch is not in this workspace.")
    if txn.confidence < 80 and txn.match_rule != "MANUAL_HUMAN_OVERRIDE":
        txn.review_status = "linked_by_user"
    txn.batch_id = batch.id
    txn.match_rule = "MANUAL_HUMAN_OVERRIDE"
    txn.confidence = 100
    txn.confirmed = True
    audit(db, ctx, "MANUAL_BANK_MATCH", f"Linked {txn.utr or txn.id} to {batch.batch_code}.", txn.id)
    db.commit()
    reconcile_org(db, ctx.org.id)
    return batch_view(db, batch)


@router.post("/bank-transactions/{txn_id}/confirm")
def confirm_bank(txn_id: str, ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    txn = get_owned_or_404(db, BankTransaction, txn_id, ctx.org.id, "That transaction is not in this workspace.")
    txn.confirmed = True
    txn.review_status = "confirmed_unmatched" if txn.batch_id is None else "matched"
    audit(db, ctx, "PDF_ROW_VERIFIED", "A person confirmed an extracted bank line.", txn.id)
    db.commit()
    from app.matching import detect_data_gaps, run_matching_tiers

    run_matching_tiers(db, ctx.org.id)
    detect_data_gaps(db, ctx.org.id)
    return bank_view(txn)


@router.post("/bank-transactions/{txn_id}/reject")
def reject_bank_candidate(txn_id: str, ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    txn = get_owned_or_404(db, BankTransaction, txn_id, ctx.org.id, "That transaction is not in this workspace.")
    txn.batch_id = None
    txn.suggested_provider = ""
    txn.match_rule = "UNMATCHED"
    txn.confidence = 0
    txn.review_status = "rejected_candidate"
    audit(db, ctx, "MATCH_CANDIDATE_REJECTED", f"Rejected candidate match on {txn.utr or txn.id}.", txn.id)
    db.commit()
    return bank_view(txn)


@router.post("/reconciliation/run")
def run_reconciliation_now(ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    from app.matching import detect_data_gaps, detect_refund_anomalies, run_matching_tiers

    match_res = run_matching_tiers(db, ctx.org.id)
    batches_count = reconcile_org(db, ctx.org.id, recompute_all=True)
    refunds_flagged = detect_refund_anomalies(db, ctx.org.id)
    gaps = detect_data_gaps(db, ctx.org.id)
    summaries = batch_summaries(db, ctx.org.id)
    discrepancies = sum(1 for item in summaries if item["status"] in {"confirmed_discrepancy", "partly_matched", "delayed"})
    cases_count = scoped_query(db, RecoveryCase, ctx.org.id).count()
    audit(db, ctx, "RECONCILIATION_RUN", f"Ran comparison across {batches_count} batches ({discrepancies} discrepancies).", ctx.org.id)
    db.commit()
    return {
        "ok": True,
        "batchesCompared": batches_count,
        "discrepanciesFound": discrepancies,
        "recoveryCasesTotal": cases_count,
        "refundsFlagged": refunds_flagged,
        "bankAutoLinked": match_res["autoLinked"],
        "bankCandidates": match_res["candidates"],
        "dataGaps": len(gaps),
    }


@router.get("/reconciliation/filters")
def list_filters(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    query = scoped_query(db, SavedFilter, ctx.org.id).filter(SavedFilter.user_id == ctx.user.id)
    total = query.count()
    rows = query.order_by(SavedFilter.id).offset((page - 1) * pageSize).limit(pageSize).all()
    items = [{"id": row.id, "name": row.name, "payload": json.loads(row.payload)} for row in rows]
    return paginated_envelope(items, total, page, pageSize)


@router.post("/reconciliation/filters")
def save_filter(body: FilterIn, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    row = SavedFilter(org_id=ctx.org.id, user_id=ctx.user.id, name=body.name, payload=json.dumps(body.payload))
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}
