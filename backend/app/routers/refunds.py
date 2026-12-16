from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Refunds"])


@router.get("/refunds")
def refunds(
    issue: str | None = None,
    provider: str | None = None,
    paymentType: str | None = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    base = scoped_query(db, Refund, ctx.org.id)
    if issue:
        base = base.filter(Refund.issue == issue)
    if provider:
        base = base.filter(Refund.provider == provider)
    if paymentType:
        base = base.filter(Refund.payment_type == paymentType)

    total_count = base.count()
    all_org_refunds = scoped_query(db, Refund, ctx.org.id).all()
    total = sum(item.amount_paise for item in all_org_refunds)
    stuck_paise = sum(item.amount_paise for item in all_org_refunds if item.issue == "stuck_refund")
    duplicate_paise = sum(item.amount_paise for item in all_org_refunds if item.issue == "duplicate_refund")
    gross = scoped_query(db, Order, ctx.org.id).with_entities(func.coalesce(func.sum(Order.gross_paise), 0)).scalar() or 1

    by_provider: dict[str, int] = {}
    by_city: dict[str, int] = {}
    by_courier: dict[str, int] = {}
    by_flow: dict[str, int] = {"cod": 0, "prepaid": 0}
    by_issue: dict[str, int] = {}
    for item in all_org_refunds:
        by_provider[item.provider] = by_provider.get(item.provider, 0) + item.amount_paise
        if item.city:
            by_city[item.city] = by_city.get(item.city, 0) + item.amount_paise
        if item.courier:
            by_courier[item.courier] = by_courier.get(item.courier, 0) + item.amount_paise
        by_flow[item.payment_type] = by_flow.get(item.payment_type, 0) + item.amount_paise
        key = item.issue or "no_issue"
        by_issue[key] = by_issue.get(key, 0) + item.amount_paise

    rows = base.order_by(Refund.refund_date.desc(), Refund.id).offset((page - 1) * pageSize).limit(pageSize).all()
    items = [
        {
            "id": item.id,
            "refundCode": item.refund_code,
            "orderNumber": item.order_number,
            "provider": item.provider,
            "paymentType": item.payment_type,
            "date": iso_date(item.refund_date),
            "amountPaise": item.amount_paise,
            "expectedPaise": item.expected_paise,
            "returnStatus": item.return_status,
            "paymentStatus": item.payment_status,
            "issue": item.issue,
            "city": item.city,
            "courier": item.courier,
            "note": item.note,
        }
        for item in rows
    ]
    return paginated_envelope(
        items,
        total_count,
        page,
        pageSize,
        summary={
            "totalPaise": total,
            "count": len(all_org_refunds),
            "rateBps": total * 10000 // gross,
            "duplicatePaise": duplicate_paise,
            "stuckPaise": stuck_paise,
        },
        breakdowns={
            "byProvider": [{"label": k, "paise": v} for k, v in sorted(by_provider.items(), key=lambda p: p[1], reverse=True)],
            "byCourier": [{"label": k, "paise": v} for k, v in sorted(by_courier.items(), key=lambda p: p[1], reverse=True)],
            "byCity": [{"label": k, "paise": v} for k, v in sorted(by_city.items(), key=lambda p: p[1], reverse=True)[:6]],
            "byFlow": [{"label": k, "paise": v} for k, v in by_flow.items()],
            "byIssue": [{"label": k, "paise": v} for k, v in sorted(by_issue.items(), key=lambda p: p[1], reverse=True)],
        },
    )
