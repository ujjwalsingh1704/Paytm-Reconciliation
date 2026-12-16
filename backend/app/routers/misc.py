from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Workspace"])


@router.get("/search")
def search(
    q: str,
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=50),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    needle = q.strip().lower()
    if len(needle) < 2:
        return paginated_envelope([], 0, page, pageSize)
    items = []
    order_filter = (Order.order_number.ilike(f"%{needle}%")) | (Order.payment_id.ilike(f"%{needle}%")) | (Order.awb.ilike(f"%{needle}%"))
    numeric = needle.replace(",", "").replace("₹", "").strip()
    if numeric.replace(".", "", 1).isdigit():
        from decimal import Decimal

        amount_paise = int(Decimal(numeric) * 100)
        order_filter = order_filter | (Order.gross_paise == amount_paise)
    order_query = scoped_query(db, Order, ctx.org.id).filter(order_filter)
    for order in order_query.limit(20).all():
        items.append({"kind": "order", "label": order.order_number, "detail": order.payment_type, "href": f"/app/reconciliation?order={order.id}"})
    for batch in scoped_query(db, Batch, ctx.org.id).filter((Batch.batch_code.ilike(f"%{needle}%")) | (Batch.utr.ilike(f"%{needle}%")) | (Batch.provider.ilike(f"%{needle}%"))).limit(20).all():
        hay = " ".join([batch.batch_code, batch.utr, batch.provider]).lower()
        if needle in hay:
            items.append({"kind": "batch", "label": batch.batch_code, "detail": batch.provider, "href": f"/app/reconciliation/{batch.id}"})
    for txn in scoped_query(db, BankTransaction, ctx.org.id).filter((BankTransaction.utr.ilike(f"%{needle}%")) | (BankTransaction.description.ilike(f"%{needle}%"))).limit(20).all():
        hay = " ".join([txn.utr, txn.description]).lower()
        if needle in hay:
            items.append({"kind": "bank", "label": txn.utr or txn.description[:40], "detail": iso_date(txn.txn_date), "href": "/app/reconciliation?tab=unmatched" if txn.batch_id is None else f"/app/reconciliation/{txn.batch_id}"})
    for case in scoped_query(db, RecoveryCase, ctx.org.id).filter((RecoveryCase.case_code.ilike(f"%{needle}%")) | (RecoveryCase.order_numbers.ilike(f"%{needle}%"))).limit(20).all():
        if needle in case.case_code.lower() or needle in case.order_numbers.lower():
            items.append({"kind": "recovery", "label": case.case_code, "detail": case.status, "href": f"/app/recovery/{case.id}"})
    total = len(items)
    start = (page - 1) * pageSize
    return paginated_envelope(items[start : start + pageSize], total, page, pageSize)


@router.get("/notifications")
def notifications(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    query = scoped_query(db, Notification, ctx.org.id)
    total = query.count()
    rows = query.order_by(Notification.created_at.desc(), Notification.id).offset((page - 1) * pageSize).limit(pageSize).all()
    items = [
        {"id": row.id, "title": row.title, "body": row.body, "href": row.href, "read": row.read, "kind": row.kind}
        for row in rows
    ]
    return paginated_envelope(items, total, page, pageSize)


@router.post("/notifications/{note_id}/read")
def read_note(note_id: str, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    row = get_owned_or_404(db, Notification, note_id, ctx.org.id, "Notification not found.")
    row.read = True
    db.commit()
    return {"ok": True}
