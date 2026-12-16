"""Read-only Shiprocket COD remittance adapter."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

import httpx
from sqlalchemy.orm import Session

from app.models import Batch, DataSource, Order

API_BASE = "https://apiv2.shiprocket.in/v1/external"


class ShiprocketAPIError(RuntimeError):
    pass


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def fetch_remittances(token: str, *, page: int = 1, per_page: int = 50, transport=None) -> list[dict]:
    try:
        with httpx.Client(timeout=20, trust_env=False, transport=transport) as client:
            resp = client.get(
                f"{API_BASE}/account/details/remittance",
                params={"page": page, "per_page": per_page},
                headers=_headers(token),
            )
    except httpx.RequestError as exc:
        raise ShiprocketAPIError("Shiprocket could not be reached. Check network access and try again.") from exc
    if resp.status_code in {401, 403}:
        raise ShiprocketAPIError("Shiprocket rejected these API credentials.")
    if resp.status_code >= 400:
        raise ShiprocketAPIError(f"Shiprocket returned HTTP {resp.status_code}.")
    try:
        payload = resp.json()
    except ValueError as exc:
        raise ShiprocketAPIError("Shiprocket returned an invalid JSON payload.") from exc
    data = payload.get("data", [])
    return data if isinstance(data, list) else []


def sync_remittances(db: Session, source: DataSource, token: str, *, today: date | None = None, transport=None) -> dict:
    today = today or date.today()
    items = fetch_remittances(token, transport=transport)
    known = {
        b.batch_code: b
        for b in db.query(Batch).filter(Batch.org_id == source.org_id, Batch.provider == "shiprocket").all()
    }
    added = 0
    linked = 0
    for row in items:
        code = str(row.get("crf_id") or row.get("remittance_id") or "")
        if not code or code in known:
            continue
        amount_paise = int((Decimal(str(row.get("remitted_amount") or 0)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        freight_paise = int((Decimal(str(row.get("freight_charges") or 0)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        raw_date = str(row.get("remittance_date") or today.isoformat())[:10]
        batch_day = date.fromisoformat(raw_date)
        batch = Batch(
            org_id=source.org_id,
            batch_code=code,
            flow="cod",
            provider="shiprocket",
            batch_date=batch_day,
            due_date=batch_day + timedelta(days=5),
            utr=str(row.get("utr") or ""),
            source_net_paise=amount_paise,
            source_fee_paise=freight_paise,
        )
        db.add(batch)
        db.flush()
        known[code] = batch
        added += 1
        for awb in row.get("awbs") or []:
            order = db.query(Order).filter(Order.org_id == source.org_id, Order.awb == str(awb)).first()
            if order and order.batch_id is None:
                order.batch_id = batch.id
                linked += 1
    source.status = "connected"
    source.last_sync_at = datetime.now(timezone.utc)
    source.last_success_at = source.last_sync_at
    source.last_error = None
    db.commit()
    return {"remittances": added, "ordersLinked": linked}
