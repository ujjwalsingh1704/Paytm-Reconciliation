from fastapi import APIRouter

from app.route_support import *



router = APIRouter(tags=["Authentication"])



@router.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie("rt_session", path="/api/v1", httponly=True, secure=settings.app_env == "production", samesite="lax")
    return {"ok": True}

@router.post("/public/contact", dependencies=[Depends(rate_limit("contact", 5, 3600))])
def contact(body: ContactIn, db: Session = Depends(get_db)):
    lead = ContactRequest(name=body.name.strip(), email=normalize_email(body.email), company=body.company.strip(), message=body.message.strip())
    db.add(lead)
    db.commit()
    from app.notifications import send_contact_notification

    return {"ok": True, "delivery": send_contact_notification(lead)}

@router.post("/auth/signup", dependencies=[Depends(rate_limit("signup", 5, 3600))])
def signup(body: SignupIn, response: Response, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == normalize_email(body.email)).one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="An account with that email already exists.")
    user = User(
        email=normalize_email(body.email),
        name=body.name.strip(),
        password_hash=hash_password(body.password),
        verify_token=secrets.token_urlsafe(18),
        verify_token_expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    org = Organization(name=body.businessName.strip())
    db.add(user)
    db.add(org)
    db.flush()
    member = Membership(org_id=org.id, user_id=user.id, role="owner")
    db.add(member)
    db.commit()
    from app.notifications import send_account_link

    if user.verify_token:
        send_account_link(user.email, "Verify your RupeeSutra email", "verify-email", user.verify_token)
    token = make_token(user.id, org.id, member.role)
    set_session_cookie(response, token)
    payload = user_payload(user, member, org, token)
    if settings.expose_dev_tokens:
        payload["devVerifyToken"] = user.verify_token
    return payload

@router.post("/auth/login", dependencies=[Depends(rate_limit("login", 10, 300))])
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == normalize_email(body.email)).one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if user.mfa_enabled:
        from app.credentials import decrypt_mfa_secret
        from app.totp import verify

        secret = decrypt_mfa_secret(user.mfa_secret or "")
        if not secret or not verify(secret, body.mfaCode or "", window=1):
            raise HTTPException(status_code=401, detail="Enter the current 6-digit authenticator code.")
    member = db.query(Membership).filter(Membership.user_id == user.id).first()
    if member is None:
        raise HTTPException(status_code=403, detail="This user is not in a workspace.")
    org = db.get(Organization, member.org_id)
    db.add(
        AuditLog(
            org_id=org.id,
            actor=user.name,
            role=member.role,
            action="LOGIN",
            summary="Signed in.",
            reference=user.id,
        )
    )
    db.commit()
    token = make_token(user.id, org.id, member.role)
    set_session_cookie(response, token)
    return user_payload(user, member, org, token)

@router.post("/auth/forgot-password", dependencies=[Depends(rate_limit("password-reset", 5, 3600))])
def forgot(body: ForgotIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == normalize_email(body.email)).one_or_none()
    token = secrets.token_urlsafe(18)
    if user:
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        from app.notifications import send_account_link

        send_account_link(user.email, "Reset your RupeeSutra password", "reset-password", token)
    response = {"ok": True, "message": "If the account exists, a reset token was created."}
    if user and settings.expose_dev_tokens:
        response["devResetToken"] = token
    return response

@router.post("/auth/reset-password", dependencies=[Depends(rate_limit("password-reset-confirm", 10, 3600))])
def reset_password(body: ResetIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == body.token, User.reset_token_expires_at > datetime.now(timezone.utc)).one_or_none()
    if user is None:
        raise HTTPException(status_code=400, detail="This reset link is invalid or already used.")
    user.password_hash = hash_password(body.password)
    user.reset_token = None
    user.reset_token_expires_at = None
    if user.verify_token == body.token:
        user.email_verified = True
        user.verify_token = None
        user.verify_token_expires_at = None
    db.commit()
    return {"ok": True}

@router.post("/auth/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verify_token == token, User.verify_token_expires_at > datetime.now(timezone.utc)).one_or_none()
    if user is None:
        raise HTTPException(status_code=400, detail="This verification link is invalid.")
    user.email_verified = True
    user.verify_token = None
    user.verify_token_expires_at = None
    db.commit()
    return {"ok": True}

@router.get("/me")
def me(ctx: Context = Depends(get_context)):
    return user_payload(ctx.user, ctx.member, ctx.org)

@router.post("/onboarding")
def onboarding(body: OnboardingIn, ctx: Context = Depends(WRITE_ADMIN), db: Session = Depends(get_db)):
    org = ctx.org
    org.onboarding_step = body.step
    org.onboarding_complete = body.complete
    if body.businessName:
        org.name = body.businessName
    if body.monthlyOrders:
        org.monthly_orders = body.monthlyOrders
    if body.codShare:
        org.cod_share = body.codShare
    if body.platforms:
        org.platforms = json.dumps(body.platforms)
    db.commit()
    return {"ok": True, "onboardingComplete": org.onboarding_complete}

@router.post("/auth/mfa")
def enable_mfa(ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    from app.credentials import encrypt_mfa_secret
    from app.totp import new_secret, provisioning_uri

    secret = new_secret()
    ctx.user.mfa_secret = encrypt_mfa_secret(secret)
    db.commit()
    uri = provisioning_uri(secret, ctx.user.email)
    return {"secret": secret, "otpauthUri": uri, "message": "Add this account to an authenticator app, then verify a current code to enable MFA."}

@router.post("/auth/mfa/verify")
def verify_mfa(body: MfaVerifyIn, ctx: Context = Depends(get_context), db: Session = Depends(get_db)):
    from app.credentials import decrypt_mfa_secret
    from app.totp import verify

    secret = decrypt_mfa_secret(ctx.user.mfa_secret or "")
    if not secret or not verify(secret, body.code, window=1):
        raise HTTPException(status_code=400, detail="That authenticator code is invalid or expired.")
    ctx.user.mfa_enabled = True
    audit(db, ctx, "MFA_ENABLED", "Enabled multi-factor authentication.", ctx.user.id)
    db.commit()
    return {"ok": True, "mfaEnabled": True}
