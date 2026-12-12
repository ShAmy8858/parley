"""Request-scoped helpers: the container, the caller's IP, rate limits, admin auth."""

from __future__ import annotations

import hmac
from typing import TYPE_CHECKING

from fastapi import Request

from app.core.errors import AppError

if TYPE_CHECKING:
    from app.container import Container


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


def client_ip(request: Request, trusted_hops: int) -> str:
    """The caller's address for rate limiting.

    Each proxy appends the address it received the request from, so only the entries the
    trusted proxies wrote can be believed. Counting from the right skips them; whatever a
    client put at the left of the header is never used.
    """
    peer = request.client.host if request.client else "unknown"
    if trusted_hops <= 0:
        return peer
    chain = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    chain = [part for part in chain if part]
    if not chain:
        return peer
    return chain[max(0, len(chain) - trusted_hops)]


async def enforce_rate_limit(container: Container, key: str) -> None:
    settings = container.settings
    minute = await container.limiter.hit(f"{key}:min", settings.rate_limit_per_minute, 60)
    if not minute.allowed:
        raise AppError(
            429,
            "rate_limited",
            "You're sending messages quickly. Wait a few seconds and try again.",
            headers={"Retry-After": str(minute.reset_seconds)},
        )
    day = await container.limiter.hit(f"{key}:day", settings.rate_limit_per_day, 86_400)
    if not day.allowed:
        raise AppError(
            429,
            "daily_limit_reached",
            "This network has used today's demo allowance. It resets at midnight UTC.",
            headers={"Retry-After": str(day.reset_seconds)},
        )


def require_admin(request: Request) -> None:
    container = get_container(request)
    expected = f"Bearer {container.settings.admin_token.get_secret_value()}"
    given = request.headers.get("authorization", "")
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise AppError(401, "unauthorized", "Admin token missing or wrong.")
