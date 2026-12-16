"""Shared adapter contract and webhook signature verification for provider integrations."""

import hashlib
import hmac
from typing import Protocol


class ProviderAdapter(Protocol):
    provider: str

    def validate_credentials(self, credentials: dict[str, str]) -> str: ...
    def sync(self, db, source, credentials: dict[str, str]) -> dict: ...


def verify_hmac_sha256(payload: bytes, signature: str, secret: str) -> bool:
    if not signature or not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())
