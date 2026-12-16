import hashlib
from fastapi import APIRouter

from app.route_support import *

router = APIRouter(tags=["Settings"])


@router.get("/settings")
def settings_view(
    auditAction: str | None = None,
    auditQuery: str | None = None,
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    members = scoped_query(db, Membership, ctx.org.id).all()
    cards = scoped_query(db, RateCard, ctx.org.id).order_by(RateCard.provider.asc(), RateCard.version.desc()).all()
    logs = []
    if ctx.role in {"owner", "admin"}:
        log_q = scoped_query(db, AuditLog, ctx.org.id)
        if auditAction:
            log_q = log_q.filter(AuditLog.action == auditAction)
        if auditQuery and auditQuery.strip():
            needle = f"%{auditQuery.strip()}%"
            log_q = log_q.filter((AuditLog.actor.ilike(needle)) | (AuditLog.summary.ilike(needle)))
        logs = log_q.order_by(AuditLog.created_at.desc()).limit(100).all()
    keys = []
    if ctx.role in {"owner", "admin"}:
        keys = scoped_query(db, ApiKey, ctx.org.id).order_by(ApiKey.created_at.desc()).all()
    prefs = (
        scoped_query(db, NotificationPreference, ctx.org.id)
        .filter(NotificationPreference.user_id == ctx.user.id)
        .one_or_none()
    )
    return {
        "organization": {
            "name": ctx.org.name,
            "timezone": ctx.org.timezone,
            "currency": ctx.org.currency,
            "dateFormat": ctx.org.date_format,
            "monthlyOrders": ctx.org.monthly_orders,
            "codShare": ctx.org.cod_share,
            "platforms": json.loads(ctx.org.platforms or "[]"),
        },
        "members": [
            {"id": member.id, "userId": member.user_id, "name": member.user.name, "email": member.user.email, "role": member.role}
            for member in members
        ],
        "rateCards": [
            {
                "id": card.id,
                "provider": card.provider,
                "label": card.label,
                "feeBps": card.fee_bps,
                "fixedFeePaise": card.fixed_fee_paise,
                "gstPercent": card.gst_percent,
                "settlementDays": card.settlement_days,
                "effectiveFrom": iso_date(card.effective_from),
                "version": card.version,
            }
            for card in cards
        ],
        "audit": [
            {
                "id": log.id,
                "at": log.created_at.isoformat() if log.created_at else "",
                "actor": log.actor,
                "role": log.role,
                "action": log.action,
                "summary": log.summary,
            }
            for log in logs
        ],
        "apiKeys": [
            {
                "id": key.id,
                "name": key.name,
                "prefix": key.key_prefix,
                "revokedAt": key.revoked_at.isoformat() if key.revoked_at else None,
                "createdAt": key.created_at.isoformat() if key.created_at else "",
            }
            for key in keys
        ],
        "notificationPreferences": {
            "emailDelays": prefs.email_delays if prefs else True,
            "emailFailedImports": prefs.email_failed_imports if prefs else True,
            "emailDeadlines": prefs.email_deadlines if prefs else True,
            "emailReports": prefs.email_reports if prefs else True,
        },
    }


@router.patch("/settings/organization")
def patch_org(body: OrgPatch, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    if body.name:
        ctx.org.name = body.name
    if body.timezone:
        ctx.org.timezone = body.timezone
    if body.currency:
        ctx.org.currency = body.currency
    if body.dateFormat:
        ctx.org.date_format = body.dateFormat
    audit(db, ctx, "SETTINGS", "Updated organization settings.", ctx.org.id)
    db.commit()
    return {"ok": True}


@router.post("/settings/invites")
def invite(body: InviteIn, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    if body.role not in {"owner", "finance", "operations", "admin"}:
        raise HTTPException(status_code=400, detail="Choose owner, finance, operations, or admin.")
    email = normalize_email(body.email)
    user = db.query(User).filter(User.email == email).one_or_none()
    invite_token = None
    if user is None:
        user = User(email=email, name=body.name, password_hash=hash_password(secrets.token_urlsafe(32)), email_verified=False)
        db.add(user)
        db.flush()
    elif not user.email_verified:
        user.name = body.name
    if not user.email_verified:
        invite_token = secrets.token_urlsafe(32)
        expiry = datetime.now(timezone.utc) + timedelta(hours=24)
        user.reset_token = invite_token
        user.reset_token_expires_at = expiry
        user.verify_token = invite_token
        user.verify_token_expires_at = expiry
    exists = scoped_query(db, Membership, ctx.org.id).filter(Membership.user_id == user.id).one_or_none()
    if exists:
        exists.role = body.role
    else:
        db.add(Membership(org_id=ctx.org.id, user_id=user.id, role=body.role))
    audit(db, ctx, "SETTINGS", f"Invited {email} as {body.role}.", user.id)
    db.commit()
    delivery = "updated"
    if invite_token:
        from app.notifications import send_account_link

        delivery = "sent" if send_account_link(email, f"Set up your {ctx.org.name} RupeeSutra account", "reset-password", invite_token) else "recorded"
    result = {"ok": True, "delivery": delivery}
    if invite_token and delivery != "sent" and settings.expose_dev_tokens:
        result["devSetupToken"] = invite_token
    return result


@router.post("/settings/rate-cards")
def add_rate(body: RateIn, ctx: Context = Depends(WRITE_FINANCE), db: Session = Depends(get_db)):
    latest = (
        scoped_query(db, RateCard, ctx.org.id)
        .filter(RateCard.provider == body.provider)
        .order_by(RateCard.version.desc())
        .first()
    )
    version = (latest.version + 1) if latest else 1
    card = RateCard(
        org_id=ctx.org.id,
        provider=body.provider,
        label=body.label,
        fee_bps=body.feeBps,
        fixed_fee_paise=body.fixedFeePaise,
        gst_percent=body.gstPercent,
        settlement_days=body.settlementDays,
        effective_from=date.fromisoformat(body.effectiveFrom[:10]),
        version=version,
    )
    db.add(card)
    audit(db, ctx, "RATE_CARD_UPDATED", f"Added rate card {body.label} (v{version}).", card.id)
    db.commit()
    reconcile_org(db, ctx.org.id)
    from app.matching import detect_data_gaps

    detect_data_gaps(db, ctx.org.id)
    return {"id": card.id, "version": version}


@router.post("/settings/api-keys")
def create_api_key(body: ApiKeyIn, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    raw_key = f"rt_live_{secrets.token_urlsafe(24)}"
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    item = ApiKey(
        org_id=ctx.org.id,
        name=body.name.strip(),
        key_prefix=raw_key[:14],
        key_hash=key_hash,
        created_by=ctx.user.id,
    )
    db.add(item)
    audit(db, ctx, "API_KEY_CREATED", f"Created API key {item.name} ({item.key_prefix}…).", item.id)
    db.commit()
    return {"id": item.id, "name": item.name, "prefix": item.key_prefix, "secretKey": raw_key}


@router.delete("/settings/api-keys/{key_id}")
def revoke_api_key(key_id: str, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    item = get_owned_or_404(db, ApiKey, key_id, ctx.org.id, "That API key is not in this workspace.")
    item.revoked_at = datetime.now(timezone.utc)
    audit(db, ctx, "API_KEY_REVOKED", f"Revoked API key {item.name}.", item.id)
    db.commit()
    return {"ok": True}


@router.put("/settings/notification-preferences")
def update_notification_preferences(
    body: NotificationPrefsIn,
    ctx: Context = Depends(get_context),
    db: Session = Depends(get_db),
):
    prefs = (
        scoped_query(db, NotificationPreference, ctx.org.id)
        .filter(NotificationPreference.user_id == ctx.user.id)
        .one_or_none()
    )
    if prefs is None:
        prefs = NotificationPreference(org_id=ctx.org.id, user_id=ctx.user.id)
        db.add(prefs)
    prefs.email_delays = body.emailDelays
    prefs.email_failed_imports = body.emailFailedImports
    prefs.email_deadlines = body.emailDeadlines
    prefs.email_reports = body.emailReports
    db.commit()
    return {"ok": True}
