"""The outbox worker: claims due rows, performs the write, retries with backoff, dead-letters.

It runs as a background task inside the API process. While the free instance sleeps,
GitHub Actions calls /admin/outbox/drain, which runs the same drain.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import random
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pydantic import ValidationError
from sqlalchemy import and_, delete, exists, or_, select

from app.alerts.sinks import Alert, AlertError, AlertSink
from app.crm.base import CRMClient, CRMError, CRMSyncPayload
from app.db.models import Conversation, Lead, OutboxItem, utcnow
from app.db.session import SessionFactory
from app.domain.ref import conversation_ref
from app.outbox.backoff import retry_delay
from app.outbox.payloads import alert_from_payload

log = logging.getLogger(__name__)

UNDELIVERED = ("pending", "in_flight", "dead")


@dataclass
class DrainReport:
    claimed: int = 0
    done: int = 0
    retrying: int = 0
    dead: int = 0
    purged: int = 0


class OutboxWorker:
    def __init__(
        self,
        sessions: SessionFactory,
        crm: CRMClient,
        alerts: AlertSink,
        *,
        base_delay_seconds: float,
        poll_seconds: float,
        lease_seconds: int,
        admin_url: str,
        clock: Callable[[], datetime] = utcnow,
        rng: random.Random | None = None,
    ) -> None:
        self._sessions = sessions
        self._crm = crm
        self._alerts = alerts
        self._base_delay = base_delay_seconds
        self._poll = poll_seconds
        self._lease = timedelta(seconds=lease_seconds)
        self._admin_url = admin_url
        self._clock = clock
        self._rng = rng or random.Random()  # noqa: S311  # jitter, not security
        self._wake = asyncio.Event()
        self._lock = asyncio.Lock()
        self._attempts: set[asyncio.Task[None]] = set()

    @property
    def crm(self) -> CRMClient:
        return self._crm

    def kick(self) -> None:
        self._wake.set()

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await self.drain()
            except Exception:  # the loop must outlive any one bad drain
                log.exception("outbox_drain_failed")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=self._poll)
            self._wake.clear()

    async def drain(self, limit: int = 25) -> DrainReport:
        report = DrainReport()
        async with self._lock:
            claimed = await self._claim(limit)
            report.claimed = len(claimed)
            for item_id in claimed:
                outcome = await self._process(item_id)
                setattr(report, outcome, getattr(report, outcome) + 1)
        if report.claimed:
            log.info(
                "outbox_drained",
                extra={
                    "claimed": report.claimed,
                    "done": report.done,
                    "retrying": report.retrying,
                    "dead": report.dead,
                },
            )
        return report

    async def _claim(self, limit: int) -> list[uuid.UUID]:
        now = self._clock()
        async with self._sessions.begin() as session:
            stmt = (
                select(OutboxItem)
                .where(
                    or_(
                        and_(OutboxItem.status == "pending", OutboxItem.next_attempt_at <= now),
                        and_(OutboxItem.status == "in_flight", OutboxItem.locked_until < now),
                    )
                )
                .order_by(OutboxItem.next_attempt_at, OutboxItem.created_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            rows = (await session.scalars(stmt)).all()
            claimed: list[uuid.UUID] = []
            busy: set[tuple[uuid.UUID, str]] = set()
            for row in rows:
                # One write per conversation per drain, so two versions of the same
                # lead never race each other to HubSpot.
                if (row.conversation_id, row.kind) in busy:
                    continue
                busy.add((row.conversation_id, row.kind))
                row.status = "in_flight"
                row.locked_until = now + self._lease
                claimed.append(row.id)
            return claimed

    async def _process(self, item_id: uuid.UUID) -> str:
        async with self._sessions() as session:
            item = await session.get(OutboxItem, item_id)
        if item is None:
            return "done"
        try:
            if item.kind == "crm_sync":
                await self._crm_sync(item)
            else:
                await self._alerts.send(alert_from_payload(item.payload))
        except (CRMError, AlertError, ValidationError, ValueError) as error:
            return await self._fail(item, str(error))
        except Exception as error:  # a bug must not stop the queue; it is recorded on the row
            log.exception("outbox_unexpected_error", extra={"outbox_id": str(item.id)})
            return await self._fail(item, f"Unexpected error: {type(error).__name__}")
        await self._finish(item.id)
        return "done"

    async def _save_step(self, item_id: uuid.UUID, result: dict[str, Any]) -> None:
        async with self._sessions.begin() as session:
            row = await session.get(OutboxItem, item_id)
            if row is not None:
                row.result = dict(result)

    async def _crm_sync(self, item: OutboxItem) -> None:
        payload = CRMSyncPayload.model_validate(item.payload)
        result: dict[str, Any] = dict(item.result or {})
        async with self._sessions() as session:
            lead = await session.scalar(
                select(Lead).where(Lead.conversation_id == item.conversation_id)
            )
        known_deal = lead.crm_deal_id if lead else None
        known_note = lead.crm_note_id if lead else None

        if "contact_id" not in result:
            result["contact_id"] = await self._crm.upsert_contact(payload.contact)
            await self._save_step(item.id, result)
        if "deal_id" not in result:
            result["deal_id"] = await self._crm.upsert_deal(
                payload.deal, result["contact_id"], known_deal
            )
            await self._save_step(item.id, result)
        if "note_id" not in result:
            result["note_id"] = await self._crm.upsert_note(
                payload.note, result["contact_id"], result["deal_id"], known_note
            )
            await self._save_step(item.id, result)

        async with self._sessions.begin() as session:
            stored = await session.scalar(
                select(Lead).where(Lead.conversation_id == item.conversation_id)
            )
            if stored is not None:
                stored.crm_contact_id = result["contact_id"]
                stored.crm_deal_id = result["deal_id"]
                stored.crm_note_id = result["note_id"]
                stored.crm_written_at = self._clock()

    async def _finish(self, item_id: uuid.UUID) -> None:
        async with self._sessions.begin() as session:
            row = await session.get(OutboxItem, item_id)
            if row is not None:
                row.status = "done"
                row.locked_until = None
                row.completed_at = self._clock()
                row.attempts += 1

    async def _fail(self, item: OutboxItem, message: str) -> str:
        now = self._clock()
        async with self._sessions.begin() as session:
            row = await session.get(OutboxItem, item.id)
            if row is None:
                return "dead"
            row.attempts += 1
            row.last_error = message[:500]
            row.locked_until = None
            if row.attempts >= row.max_attempts:
                row.status = "dead"
                outcome = "dead"
            else:
                row.status = "pending"
                delay = retry_delay(row.attempts, self._base_delay, self._rng)
                row.next_attempt_at = now + timedelta(seconds=delay)
                outcome = "retrying"
            attempts, kind = row.attempts, row.kind
        log.warning(
            "outbox_attempt_failed",
            extra={
                "outbox_id": str(item.id),
                "attempts": attempts,
                "outcome": outcome,
                "error": message,
            },
        )
        if outcome == "dead":
            await self._dead_letter_alert(item, kind, attempts, message)
        return outcome

    async def _dead_letter_alert(
        self, item: OutboxItem, kind: str, attempts: int, message: str
    ) -> None:
        what = "CRM write" if kind == "crm_sync" else "Handoff alert"
        alert = Alert(
            title=f"{what} failed after {attempts} attempts",
            lines=(
                f"Lead {conversation_ref(item.conversation_id)}.",
                f"Last error: {message}",
                "The lead is safe in Parley's database. Retry it from the owner view.",
            ),
            link=self._admin_url,
        )
        try:
            await self._alerts.send(alert)
        except AlertError:
            log.exception("dead_letter_alert_failed", extra={"outbox_id": str(item.id)})

    async def retry(self, item_id: uuid.UUID) -> OutboxItem | None:
        """Give a dead or waiting row a fresh set of attempts, starting now."""
        row = await self._reset(item_id)
        self.kick()
        return row

    async def retry_now(self, item_id: uuid.UUID, *, wait_seconds: float) -> OutboxItem | None:
        """Reset a row, try it once straight away and wait up to wait_seconds for the result.

        The attempt holds the drain lock, so the background loop cannot race it, and it keeps
        running if the wait ends first. The returned row says what happened: done, pending
        with a new error, or still pending or in flight when the wait ran out.
        """
        if await self._reset(item_id) is None:
            return None
        attempt = asyncio.create_task(self._attempt_now(item_id))
        self._attempts.add(attempt)
        attempt.add_done_callback(self._attempt_finished)
        await asyncio.wait({attempt}, timeout=wait_seconds)
        async with self._sessions() as session:
            return await session.get(OutboxItem, item_id)

    async def close(self) -> None:
        """Stop attempts still running at shutdown. Their lease lets a later drain pick them up."""
        for attempt in self._attempts:
            attempt.cancel()
        await asyncio.gather(*self._attempts, return_exceptions=True)

    async def _reset(self, item_id: uuid.UUID) -> OutboxItem | None:
        async with self._sessions.begin() as session:
            row = await session.get(OutboxItem, item_id)
            if row is None:
                return None
            if row.status in ("pending", "dead"):
                row.status = "pending"
                row.attempts = 0
                row.next_attempt_at = self._clock()
                row.locked_until = None
        return row

    async def _attempt_now(self, item_id: uuid.UUID) -> None:
        async with self._lock:
            # The background loop may have taken the row while this waited for the lock.
            # It then finished it before letting go, and there is nothing left to do.
            if await self._claim_one(item_id):
                outcome = await self._process(item_id)
                log.info("outbox_retried", extra={"outbox_id": str(item_id), "outcome": outcome})

    async def _claim_one(self, item_id: uuid.UUID) -> bool:
        async with self._sessions.begin() as session:
            row = await session.scalar(
                select(OutboxItem)
                .where(OutboxItem.id == item_id, OutboxItem.status == "pending")
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return False
            row.status = "in_flight"
            row.locked_until = self._clock() + self._lease
            return True

    def _attempt_finished(self, attempt: asyncio.Task[None]) -> None:
        self._attempts.discard(attempt)
        if not attempt.cancelled() and (error := attempt.exception()) is not None:
            log.error("outbox_retry_failed", exc_info=error)

    async def purge(self, retention_days: int) -> int:
        """Delete conversations older than the retention period, unless a write is undelivered."""
        cutoff = self._clock() - timedelta(days=retention_days)
        undelivered = exists().where(
            OutboxItem.conversation_id == Conversation.id, OutboxItem.status.in_(UNDELIVERED)
        )
        async with self._sessions.begin() as session:
            result = await session.execute(
                delete(Conversation)
                .where(Conversation.updated_at < cutoff, ~undelivered)
                .execution_options(synchronize_session=False)
            )
            return int(getattr(result, "rowcount", 0) or 0)
