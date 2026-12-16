import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db, set_tenant_context
from app.settings import settings

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 210_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 210_000).hex()
    return secrets.compare_digest(check, digest)


def make_token(user_id: str, org_id: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "org": org_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def read_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Your session has expired. Sign in again.") from exc


class Context:
    def __init__(self, user, member, org):
        self.user = user
        self.member = member
        self.org = org
        self.role = member.role


def get_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Context:
    from app.models import Membership, Organization, User

    # Prefer an explicitly supplied bearer token, then fall back to the
    # HttpOnly browser session cookie.
    token = credentials.credentials if credentials is not None else request.cookies.get("rt_session")
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    payload = read_token(token)
    set_tenant_context(db, payload["org"])
    user = db.get(User, payload["sub"])
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    member = (
        db.query(Membership)
        .filter(Membership.user_id == user.id, Membership.org_id == payload["org"])
        .one_or_none()
    )
    if member is None:
        raise HTTPException(status_code=401, detail="You no longer have access to this workspace.")
    org = db.get(Organization, member.org_id)
    return Context(user, member, org)


def require(*roles: str):
    def dependency(ctx: Context = Depends(get_context)) -> Context:
        if ctx.role not in roles:
            raise HTTPException(status_code=403, detail="Your role cannot perform this action.")
        return ctx

    return dependency
