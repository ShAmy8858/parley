"""Writing outbox rows. Always called inside the transaction that changed the lead."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import OutboxItem


async def enqueue(
    session: AsyncSession,
    *,
    kind: Literal["crm_sync", "handoff_alert"],
    key: str,
    conversation_id: uuid.UUID,
    payload: dict[str, Any],
    max_attempts: int,
    now: datetime,
) -> bool:
    """Add a row unless one with the same idempotency key exists. True if added."""
    existing = await session.scalar(select(OutboxItem.id).where(OutboxItem.idempotency_key == key))
    if existing is not None:
        return False
    session.add(
        OutboxItem(
            conversation_id=conversation_id,
            kind=kind,
            idempotency_key=key,
            payload=payload,
            status="pending",
            attempts=0,
            max_attempts=max_attempts,
            next_attempt_at=now,
            result={},
        )
    )
    return True
