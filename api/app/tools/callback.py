"""request_callback: hand the visitor to a person.

Records a handoff and queues the alert to Slack or Discord in the caller's
transaction, so the handoff and its alert are written together or not at all.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Handoff, Lead
from app.dialogue.plan import HandoffReason
from app.outbox.payloads import alert_to_payload, build_handoff_alert, lead_summary
from app.outbox.queue import enqueue


async def request_callback(
    session: AsyncSession,
    conversation: Conversation,
    lead: Lead,
    reason: HandoffReason,
    *,
    admin_url: str,
    max_attempts: int,
    now: datetime,
) -> None:
    session.add(
        Handoff(
            conversation_id=conversation.id,
            reason=reason.value,
            summary=lead_summary(lead) or "No details captured yet.",
        )
    )
    alert = build_handoff_alert(conversation, lead, reason, admin_url)
    await enqueue(
        session,
        kind="handoff_alert",
        key=f"handoff:{conversation.id}:{reason.value}",
        conversation_id=conversation.id,
        payload=alert_to_payload(alert),
        max_attempts=max_attempts,
        now=now,
    )
