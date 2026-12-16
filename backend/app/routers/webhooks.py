from fastapi import APIRouter, Header, Request

from app.integrations.base import verify_hmac_sha256
from app.route_support import *

router = APIRouter(tags=["Webhooks"])


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    raw = await request.body()
    secret = settings.jwt_secret
    if not verify_hmac_sha256(raw, x_razorpay_signature, secret):
        raise HTTPException(status_code=401, detail="Invalid Razorpay webhook signature.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Malformed webhook JSON.") from exc
    event_name = str(payload.get("event") or "unknown")
    return {"ok": True, "receivedEvent": event_name}
