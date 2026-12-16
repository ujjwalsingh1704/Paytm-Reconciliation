from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Recovery"])


class BulkStatusIn(BaseModel):
    caseIds: list[str] = Field(min_length=1, max_length=100)
    status: str


@router.get("/recovery-cases")
def recovery_list(
    status: str | None = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    query = scoped_query(db, RecoveryCase, ctx.org.id)
    if status:
        query = query.filter(RecoveryCase.status == status)
    total = query.count()
    rows = query.order_by(RecoveryCase.created_at.desc(), RecoveryCase.id).offset((page - 1) * pageSize).limit(pageSize).all()
    return paginated_envelope([_case_summary(item) for item in rows], total, page, pageSize)


@router.post("/recovery-cases/from-batch/{batch_id}")
def create_case_from_batch(batch_id: str, ctx: Context = Depends(WRITE_RECOVERY), db: Session = Depends(get_db)):
    batch = get_owned_or_404(db, Batch, batch_id, ctx.org.id, "That batch is not in this workspace.")
    existing = (
        scoped_query(db, RecoveryCase, ctx.org.id)
        .filter(RecoveryCase.batch_id == batch.id)
        .first()
    )
    if existing is not None:
        return {**_case_summary(existing), "alreadyExists": True}

    view = batch_view(db, batch)
    gap_paise = max(view["expectedVsBankPaise"], 0)
    if gap_paise <= 0:
        raise HTTPException(status_code=400, detail="This batch has no open shortfall to dispute.")

    from app.present import inr

    order_nums = ", ".join(order["orderNumber"] for order in view["orders"][:10])
    issue_type = view["reason"] or "UNKNOWN"
    case_code = f"REC-{secrets.token_hex(2).upper()}"
    evidence = [
        f"Batch {batch.batch_code} ({batch.provider})",
        f"Expected net {inr(view['expectedPaise'])}, source reported {inr(view['sourcePaise'])}, bank received {inr(view['bankPaise'])}",
        f"UTR: {batch.utr or 'Not recorded'}",
        f"Orders: {order_nums or 'See batch detail'}",
    ]
    draft = (
        f"Hello {batch.provider.title()} support,\n\n"
        f"We identified a shortfall of {inr(gap_paise)} on batch {batch.batch_code} "
        f"(UTR: {batch.utr or 'not recorded'}). Our rate-card net expectation is {inr(view['expectedPaise'])}, "
        f"while bank credits total {inr(view['bankPaise'])}. "
        f"Affected orders: {order_nums or 'attached'}.\n\n"
        f"Please share the adjustment breakdown or credit the difference.\n\n"
        f"{ctx.org.name}"
    )
    item = RecoveryCase(
        org_id=ctx.org.id,
        case_code=case_code,
        batch_id=batch.id,
        amount_paise=gap_paise,
        issue_type=issue_type,
        counterparty=batch.provider.title(),
        deadline=date.today() + timedelta(days=7),
        status="found",
        owner_name=ctx.user.name,
        order_numbers=order_nums,
        evidence=json.dumps(evidence),
        draft=draft,
    )
    db.add(item)
    db.flush()
    db.add(RecoveryEvent(org_id=ctx.org.id, case_id=item.id, actor=ctx.user.name, action=f"Opened from batch {batch.batch_code}."))
    audit(db, ctx, "RECOVERY_CREATED", f"Created {case_code} from {batch.batch_code} ({inr(gap_paise)}).", item.id)
    db.commit()
    return {**_case_summary(item), "alreadyExists": False}


@router.post("/recovery-cases/bulk-status")
def recovery_bulk_status(body: BulkStatusIn, ctx: Context = Depends(WRITE_RECOVERY), db: Session = Depends(get_db)):
    if body.status not in ALLOWED_STATUS:
        raise HTTPException(status_code=400, detail="That status is not in the recovery workflow.")
    if body.status == "submitted":
        raise HTTPException(status_code=409, detail="Nothing was sent. Connect an outbound integration before submitting disputes.")
    updated = 0
    for case_id in body.caseIds:
        item = _own_case(db, ctx, case_id)
        item.status = body.status
        if body.status == "approved":
            item.approved_for_send = False
        db.add(RecoveryEvent(org_id=ctx.org.id, case_id=item.id, actor=ctx.user.name, action=f"Bulk status set to {body.status.replace('_', ' ')}."))
        updated += 1
    audit(db, ctx, "RECOVERY_BULK_STATUS", f"Updated {updated} case(s) to {body.status}.", "")
    db.commit()
    return {"ok": True, "updated": updated, "sent": False}


@router.get("/recovery-cases/{case_id}")
def recovery_detail(case_id: str, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    item = _own_case(db, ctx, case_id)
    events = (
        scoped_query(db, RecoveryEvent, ctx.org.id)
        .filter(RecoveryEvent.case_id == item.id)
        .order_by(RecoveryEvent.at.asc())
        .all()
    )
    body = _case_summary(item)
    body.update(
        {
            "evidence": json.loads(item.evidence or "[]"),
            "draft": item.draft,
            "notes": item.notes,
            "approvedForSend": item.approved_for_send,
            "events": [{"at": event.at.isoformat(), "actor": event.actor, "action": event.action} for event in events],
        }
    )
    return body


@router.get("/recovery-cases/{case_id}/evidence-pack")
def recovery_evidence_pack(case_id: str, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    item = _own_case(db, ctx, case_id)
    batch = scoped_query(db, Batch, ctx.org.id).filter(Batch.id == item.batch_id).one_or_none() if item.batch_id else None
    batch_data = batch_view(db, batch) if batch else None
    events = (
        scoped_query(db, RecoveryEvent, ctx.org.id)
        .filter(RecoveryEvent.case_id == item.id)
        .order_by(RecoveryEvent.at.asc())
        .all()
    )
    return {
        "case": _case_summary(item),
        "evidence": json.loads(item.evidence or "[]"),
        "batchComparison": {
            "batchCode": batch_data["batchCode"],
            "utr": batch_data["utr"],
            "expectedPaise": batch_data["expectedPaise"],
            "sourcePaise": batch_data["sourcePaise"],
            "bankPaise": batch_data["bankPaise"],
            "differencePaise": batch_data["expectedVsBankPaise"],
        } if batch_data else None,
        "draft": item.draft,
        "events": [{"at": e.at.isoformat(), "actor": e.actor, "action": e.action} for e in events],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "outboundSent": False,
    }


@router.post("/recovery-cases/{case_id}/status")
def recovery_status(case_id: str, body: StatusIn, ctx: Context = Depends(WRITE_RECOVERY), db: Session = Depends(get_db)):
    if body.status not in ALLOWED_STATUS:
        raise HTTPException(status_code=400, detail="That status is not in the recovery workflow.")
    item = _own_case(db, ctx, case_id)
    if body.status == "submitted":
        raise HTTPException(status_code=409, detail="Nothing was sent. Connect an outbound integration before submitting a dispute.")
    item.status = body.status
    if body.status == "approved":
        item.approved_for_send = False
    db.add(RecoveryEvent(org_id=ctx.org.id, case_id=item.id, actor=ctx.user.name, action=f"Status set to {body.status.replace('_', ' ')}."))
    audit(db, ctx, "RECOVERY_STATUS", f"{item.case_code} is now {body.status}.", item.id)
    db.commit()
    return {"ok": True, "status": item.status, "sent": False}


@router.post("/recovery-cases/{case_id}/notes")
def recovery_note(case_id: str, body: NoteIn, ctx: Context = Depends(WRITE_RECOVERY), db: Session = Depends(get_db)):
    item = _own_case(db, ctx, case_id)
    item.notes = (item.notes + "\n" if item.notes else "") + f"{ctx.user.name}: {body.note}"
    db.add(RecoveryEvent(org_id=ctx.org.id, case_id=item.id, actor=ctx.user.name, action=body.note))
    db.commit()
    return {"ok": True}


@router.post("/recovery-cases/{case_id}/draft")
def save_draft(case_id: str, body: DraftIn, ctx: Context = Depends(WRITE_RECOVERY), db: Session = Depends(get_db)):
    item = _own_case(db, ctx, case_id)
    item.draft = body.draft
    db.commit()
    return {"ok": True}


@router.post("/recovery-cases/{case_id}/regenerate")
def regenerate(case_id: str, ctx: Context = Depends(WRITE_RECOVERY), db: Session = Depends(get_db)):
    item = _own_case(db, ctx, case_id)
    from app.present import inr

    item.draft = (
        f"Hello {item.counterparty},\n\n"
        f"Case {item.case_code} concerns {inr(item.amount_paise)} on orders {item.order_numbers or 'listed in the evidence'}. "
        f"The issue recorded in our ledger is {item.issue_type.replace('_', ' ').lower()}. "
        f"Please share the supporting calculation or return the amount.\n\n"
        f"This draft was generated from stored case fields. It has not been sent.\n"
    )
    db.commit()
    return {"draft": item.draft}
