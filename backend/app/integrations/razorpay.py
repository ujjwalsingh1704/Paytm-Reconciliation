"""Read-only Razorpay settlement API client and workspace sync."""

from calendar import monthrange
from datetime import date, datetime, timedelta, timezone

import httpx
from sqlalchemy.orm import Session

from app.models import Batch, DataSource, Order

API_BASE = "https://api.razorpay.com/v1"


class RazorpayAPIError(RuntimeError):
    pass


def _get(path: str, params: dict, key_id: str, key_secret: str, transport=None) -> dict:
    try:
        with httpx.Client(timeout=20, trust_env=False, transport=transport) as client:
            response = client.get(f"{API_BASE}{path}", params=params, auth=(key_id, key_secret))
    except httpx.RequestError as exc:
        raise RazorpayAPIError("Razorpay could not be reached. Check network access and try again.") from exc
    if response.status_code in {401, 403}:
        raise RazorpayAPIError("Razorpay rejected these API credentials. Check the key and account permissions.")
    if response.status_code >= 400:
        raise RazorpayAPIError(f"Razorpay returned an API error (HTTP {response.status_code}).")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RazorpayAPIError("Razorpay returned an unreadable response.") from exc
    if not isinstance(payload, dict):
        raise RazorpayAPIError("Razorpay returned an unexpected response format.")
    return payload


def validate_credentials(key_id: str, key_secret: str, transport=None) -> str:
    _get("/settlements/", {"count": 1, "skip": 0}, key_id, key_secret, transport)
    return "test" if key_id.startswith("rzp_test_") else "live" if key_id.startswith("rzp_live_") else "unknown"


def _all_pages(path: str, params: dict, key_id: str, key_secret: str, *, page_size: int, transport=None, max_pages: int = 100) -> list[dict]:
    results: list[dict] = []
    for page in range(max_pages):
        request = {**params, "count": page_size, "skip": page * page_size}
        payload = _get(path, request, key_id, key_secret, transport)
        items = payload.get("items", [])
        if not isinstance(items, list):
            raise RazorpayAPIError("Razorpay returned an invalid settlement collection.")
        results.extend(item for item in items if isinstance(item, dict))
        if len(items) < page_size:
            return results
    raise RazorpayAPIError("Razorpay returned too many pages. Narrow the date range and sync again.")


def _months_between(start: date, end: date):
    current = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    while current <= last:
        yield current.year, current.month
        current = date(current.year + (current.month == 12), current.month % 12 + 1, 1)


def sync_settlements(db: Session, source: DataSource, key_id: str, key_secret: str, *, today: date | None = None, transport=None) -> dict:
    today = today or date.today()
    end_time = datetime.combine(today, datetime.max.time(), tzinfo=timezone.utc)
    if source.last_sync_at:
        previous = source.last_sync_at
        if previous.tzinfo is None:
            previous = previous.replace(tzinfo=timezone.utc)
        start_time = previous - timedelta(days=3)  # Small overlap catches late updates without losing idempotency.
    else:
        start_time = end_time - timedelta(days=90)
    start_day = start_time.date()
    start_ts, end_ts = int(start_time.timestamp()), int(end_time.timestamp())
    settlements = _all_pages("/settlements/", {"from": start_ts, "to": end_ts}, key_id, key_secret, page_size=100, transport=transport)
    usable = [item for item in settlements if item.get("status") in {"processed", "created"} and item.get("id") and item.get("currency", "INR") == "INR"]
    known: dict[str, Batch] = {
        batch.batch_code: batch
        for batch in db.query(Batch).filter(Batch.org_id == source.org_id, Batch.provider == "razorpay").all()
    }
    batches_added = 0
    batch_ids: set[str] = set()
    for item in usable:
        code = str(item["id"])
        batch_ids.add(code)
        if code in known:
            continue
        try:
            amount = int(item["amount"])
            settled_at = int(item.get("created_at") or start_ts)
        except (KeyError, TypeError, ValueError):
            continue
        batch_day = datetime.fromtimestamp(settled_at, timezone.utc).date()
        batch = Batch(
            org_id=source.org_id,
            batch_code=code,
            flow="prepaid",
            provider="razorpay",
            batch_date=batch_day.isoformat(),
            due_date=(batch_day + timedelta(days=3)).isoformat(),
            utr=str(item.get("utr") or ""),
            source_net_paise=amount,
            source_fee_paise=int(item.get("fees") or 0),
        )
        db.add(batch)
        db.flush()
        known[code] = batch
        batches_added += 1

    orders_added = 0
    orders_linked = 0
    for year, month in _months_between(start_day, today):
        rows = _all_pages(
            "/settlements/recon/combined",
            {"year": year, "month": month},
            key_id,
            key_secret,
            page_size=1000,
            transport=transport,
        )
        for item in rows:
            if item.get("type") != "payment" or not item.get("settled"):
                continue
            settlement_id = str(item.get("settlement_id") or "")
            batch = known.get(settlement_id)
            if not batch:
                continue
            payment_id = str(item.get("entity_id") or item.get("payment_id") or "")
            reference = str(item.get("order_receipt") or item.get("order_id") or payment_id)[:64]
            if not payment_id or not reference:
                continue
            order = db.query(Order).filter(Order.org_id == source.org_id, Order.payment_id == payment_id).one_or_none()
            if order is None:
                order = db.query(Order).filter(Order.org_id == source.org_id, Order.order_number == reference).first()
                if order is not None and order.payment_id and order.payment_id != payment_id:
                    reference = f"{reference[:42]}-{payment_id[-20:]}"
                    order = None
            if order is None:
                created = int(item.get("created_at") or start_ts)
                order_day = datetime.fromtimestamp(created, timezone.utc).date().isoformat()
                order = Order(
                    org_id=source.org_id,
                    order_number=reference,
                    order_date=order_day,
                    payment_type="prepaid",
                    provider="razorpay",
                    payment_id=payment_id,
                    gross_paise=int(item.get("amount") or 0),
                    fee_paise=int(item.get("fee") or 0),
                    gst_paise=int(item.get("tax") or 0),
                    source_file="razorpay-api",
                    source_row=payment_id,
                )
                db.add(order)
                orders_added += 1
            if order.batch_id in {None, batch.id}:
                if order.batch_id is None:
                    order.batch_id = batch.id
                    orders_linked += 1
            else:
                continue

    from app.engine import recompute_order_expectation, reconcile_org

    db.flush()
    for order in db.query(Order).filter(Order.org_id == source.org_id, Order.provider == "razorpay", Order.expected_net_paise == 0).all():
        recompute_order_expectation(db, order)
    source.status = "connected"
    source.last_sync_at = datetime.now(timezone.utc)
    source.last_success_at = source.last_sync_at
    source.last_error = None
    db.commit()
    reconcile_org(db, source.org_id)
    return {"settlements": batches_added, "paymentRows": orders_added, "ordersLinked": orders_linked, "windowStart": start_day.isoformat(), "windowEnd": today.isoformat()}
