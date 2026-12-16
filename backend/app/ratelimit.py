"""Redis fixed-window limits for public authentication endpoints."""

import time
from typing import Any

from fastapi import HTTPException, Request

from app.settings import settings

_client: Any = None


def _redis():
    global _client
    if _client is None:
        import redis

        _client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=0.5, socket_timeout=0.5)
    return _client


def rate_limit(bucket: str, limit: int, window_seconds: int):
    def dependency(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        key = f"rl:{bucket}:{ip}:{int(time.time() // window_seconds)}"
        try:
            client = _redis()
            count = client.incr(key)
            if count == 1:
                client.expire(key, window_seconds + 1)
        except Exception:
            return
        if count > limit:
            raise HTTPException(429, "Too many attempts. Wait and try again.", headers={"Retry-After": str(window_seconds)})

    return dependency
