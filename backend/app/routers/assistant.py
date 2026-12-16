from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Assistant"])


@router.get("/assistant/suggestions")
def suggestions():
    return {
        "items": [
            "How much COD money is pending?",
            "Which settlements are delayed?",
            "Show unmatched bank credits.",
            "Which courier has the highest deductions?",
            "Which refunds are stuck?",
            "How much money was recovered?",
        ]
    }


@router.get("/assistant/messages")
def assistant_history(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    query = scoped_query(db, AssistantMessage, ctx.org.id).filter(AssistantMessage.user_id == ctx.user.id)
    total = query.count()
    rows = query.order_by(AssistantMessage.created_at.asc(), AssistantMessage.id).offset((page - 1) * pageSize).limit(pageSize).all()
    items = [{"id": row.id, "role": row.role, "content": row.content, "payload": json.loads(row.payload or "{}")} for row in rows]
    return paginated_envelope(items, total, page, pageSize)


@router.post("/assistant")
def ask(body: AskIn, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    import os
    import httpx
    from app.assistant import reply

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        orders_count = scoped_query(db, Order, ctx.org.id).count()
        batches_count = scoped_query(db, SettlementBatch, ctx.org.id).count()
        recovery_count = scoped_query(db, RecoveryCase, ctx.org.id).count()
        bank_count = scoped_query(db, BankTransaction, ctx.org.id).count()
        workspace_context = (
            f"You are RupeeTrace AI Copilot inside the merchant workspace for '{ctx.org.name}'. "
            f"Live workspace counts: {orders_count} orders, {batches_count} settlement batches, "
            f"{bank_count} bank transactions, {recovery_count} recovery cases. "
            "Answer the user's reconciliation question concisely in 3-4 bullet points with actionable next steps."
        )
        for model_name in ("gemini-3.5-flash", "gemini-3.5-flash-lite"):
            try:
                resp = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                    headers={"x-goog-api-key": api_key},
                    json={
                        "contents": [
                            {"role": "user", "parts": [{"text": f"{workspace_context}\n\nQuestion: {body.message}"}]}
                        ],
                        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 350},
                    },
                    timeout=30.0,
                )
                if resp.status_code in (404, 429, 500, 502, 503, 504):
                    continue
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return {"answer": text, "mode": "gemini", "model": model_name}
            except Exception:
                continue

    result = reply(db, ctx.org.id, body.message, body.contextId)
    return result


class DemoAskIn(BaseModel):
    prompt: str


@router.post("/assistant/demo")
def ask_demo(body: DemoAskIn):
    """Public live-AI demo endpoint for the Paytm Hackathon Copilot."""
    import os
    import httpx

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    system_context = (
        "You are RupeeTrace AI Copilot, an autonomous financial reconciliation and MDR-leakage "
        "auditor built for Paytm merchants. Analyze the following sample merchant ledger:\n"
        "- Paytm PG Settlement #SET-481: 42 orders, ₹2,48,500 gross, ₹2,45,870 reported, ₹18,400 short vs expected.\n"
        "- Refund holdbacks: ORD-9042 (₹9,200) and ORD-9088 (₹8,080); MDR/GST variance ₹1,120.\n"
        "- Secondary gateway: 47 corporate card txns billed at 2.40% instead of contracted 1.85% (₹14,650/wk leakage).\n"
        "- Bank PDF (ICICI): 14 unlinked NEFT/IMPS credits, 13 matched (₹3,84,200), 1 duplicate ₹4,200 debit.\n"
        "Answer concisely in 3-4 bullet points with exact ₹ numbers and a clear Paytm Payment Mix recommendation."
    )

    if not api_key:
        return {
            "mode": "fallback",
            "model": "demo-rule-engine",
            "answer": (
                "GEMINI_API_KEY is not set in backend environment. "
                "Set GEMINI_API_KEY and restart uvicorn to get live Gemini responses. "
                "Sample finding: Paytm Settlement #SET-481 has ₹18,400 variance (2 refund holdbacks + ₹1,120 MDR/GST)."
            ),
        }

    models_to_try = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash"]
    payload = {
        "contents": [
            {"role": "user", "parts": [{"text": f"{system_context}\n\nMerchant Question: {body.prompt}"}]}
        ],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 350},
    }
    last_error = None
    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        try:
            resp = httpx.post(
                url,
                headers={"x-goog-api-key": api_key},
                json=payload,
                timeout=30.0,
            )
            if resp.status_code in (404, 429, 500, 502, 503, 504):
                last_error = f"{model_name}: {resp.status_code}"
                continue
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return {"mode": "gemini", "model": model_name, "answer": text}
        except Exception as exc:
            last_error = str(exc)
            break

    return {
        "mode": "error",
        "model": models_to_try[0],
        "answer": f"Live Gemini call failed: {last_error}",
    }
    db.add(AssistantMessage(org_id=ctx.org.id, user_id=ctx.user.id, role="user", content=body.message))
    db.add(AssistantMessage(org_id=ctx.org.id, user_id=ctx.user.id, role="assistant", content=result["explanation"], payload=json.dumps(result)))
    db.commit()
    return result
