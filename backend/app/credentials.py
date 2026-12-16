"""Encrypt provider secrets and MFA secrets before they are persisted."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.settings import settings

_MFA_PREFIX = "enc:v1:"


def _fernet() -> Fernet:
    if not settings.credential_encryption_key:
        raise RuntimeError("Set CREDENTIAL_ENCRYPTION_KEY before connecting a provider.")
    try:
        return Fernet(settings.credential_encryption_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise RuntimeError("CREDENTIAL_ENCRYPTION_KEY is not a valid Fernet key.") from exc


def _mfa_fernet() -> Fernet:
    if settings.credential_encryption_key:
        return _fernet()
    if settings.app_env.lower() == "production":
        raise RuntimeError("Set CREDENTIAL_ENCRYPTION_KEY before enrolling MFA in production.")
    digest = hashlib.sha256(f"{settings.jwt_secret}:mfa-at-rest".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_credentials(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_credentials(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError, ValueError) as exc:
        raise RuntimeError("Stored provider credentials could not be decrypted. Check the configured encryption key.") from exc


def encrypt_mfa_secret(secret: str) -> str:
    token = _mfa_fernet().encrypt(secret.encode("utf-8")).decode("ascii")
    return f"{_MFA_PREFIX}{token}"


def decrypt_mfa_secret(stored: str) -> str:
    if not stored:
        return ""
    if not stored.startswith(_MFA_PREFIX):
        return stored
    raw_token = stored.removeprefix(_MFA_PREFIX)
    try:
        return _mfa_fernet().decrypt(raw_token.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError, ValueError) as exc:
        raise RuntimeError("Stored MFA secret could not be decrypted.") from exc
