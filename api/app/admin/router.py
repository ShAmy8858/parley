"""Owner endpoints. Every route needs the admin bearer token.

The web page calls them server-side, so the token never reaches a browser. Actions that
change state are written to the audit log (logger "app.audit").
"""

from __future__ import annotations

import base64
import binascii
import logging
import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import Row, func, select

from app.container import Container
from app.core.deps import client_ip, get_container, require_admin
from app.core.errors import AppError
from app.db.models import Conversation, Handoff, Lead, OutboxItem, TierValue, utcnow
from app.domain.phone import display_phone
from app.domain.ref import conversation_ref

audit = logging.getLogger("app.audit")

# How long a retry waits for its attempt. It stays under the web app's 20-second call timeout;
# a slower attempt carries on and the owner view shows it as running.
RETRY_WAIT_SECONDS = 12.0

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

OutboxStatus = Literal["pending", "in_flight", "done", "dead"]
MAX_PAGE = 50
# The owner reads days in Pakistan time. Pakistan keeps no daylight saving, so a fixed
# offset is exact and needs no time zone database (Windows has none built in).
PAKISTAN = timezone(timedelta(hours=5), "PKT")


class TierCounts(BaseModel):
    hot: int
    warm: int
    cold: int


class DayCount(BaseModel):
    day: date
    conversations: int
    hot: int
    warm: int
    cold: int


class Summary(BaseModel):
    window_days: int
    conversations: int
    leads_with_phone: int
    confirmed: int
    tiers: TierCounts
    handoffs: int
    outbox: dict[str, int]
    crm_provider: str
    crm_label: str
    crm_fault: bool
    llm: str
    alerts: str
    daily: list[DayCount]


class OutboxRow(BaseModel):
    id: uuid.UUID
    kind: str
    ref: str
    lead_name: str | None
    status: OutboxStatus
    attempts: int
    max_attempts: int
    next_attempt_at: datetime | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class OutboxPage(BaseModel):
    items: list[OutboxRow]
    next_cursor: str | None


class HandoffRow(BaseModel):
    id: uuid.UUID
    ref: str
    reason: str
    summary: str
    name: str | None
    phone: str | None
    created_at: datetime


class LeadRow(BaseModel):
    ref: str
    name: str | None
    phone: str | None
    city: str | None
    score: int | None
    tier: str | None
    status: str
    channel: str
    updated_at: datetime


class DrainResult(BaseModel):
    claimed: int
    done: int
    retrying: int
    dead: int
    purged: int


class FaultRequest(BaseModel):
    enabled: bool


class FaultState(BaseModel):
    crm_down: bool


class ClientIpCheck(BaseModel):
    socket_peer: str
    forwarded_for: list[str]
    trusted_proxy_hops: int
    resolved: str


@router.get("/summary", response_model=Summary)
async def summary(
    days: int = Query(default=7, ge=1, le=90), container: Container = Depends(get_container)
) -> Summary:
    since = utcnow() - timedelta(days=days)
    async with container.sessions() as session:
        conversations = await session.scalar(
            select(func.count()).select_from(Conversation).where(Conversation.created_at >= since)
        )
        with_phone = await session.scalar(
            select(func.count())
            .select_from(Lead)
            .where(Lead.created_at >= since, Lead.phone_e164.is_not(None))
        )
        confirmed = await session.scalar(
            select(func.count())
            .select_from(Lead)
            .where(Lead.created_at >= since, Lead.status.in_(("confirmed", "handed_off")))
        )
        tier_rows = (
            await session.execute(
                select(Lead.tier, func.count())
                .where(Lead.created_at >= since, Lead.tier.is_not(None))
                .group_by(Lead.tier)
            )
        ).all()
        handoffs = await session.scalar(
            select(func.count()).select_from(Handoff).where(Handoff.created_at >= since)
        )
        outbox_rows = (
            await session.execute(
                select(OutboxItem.status, func.count()).group_by(OutboxItem.status)
            )
        ).all()
        lead_days = (
            await session.execute(
                select(Lead.created_at, Lead.tier).where(Lead.created_at >= since)
            )
        ).all()
    tiers = {tier: count for tier, count in tier_rows}
    outbox = {status: 0 for status in ("pending", "in_flight", "done", "dead")}
    outbox.update({status: count for status, count in outbox_rows})
    return Summary(
        window_days=days,
        conversations=conversations or 0,
        leads_with_phone=with_phone or 0,
        confirmed=confirmed or 0,
        tiers=TierCounts(
            hot=tiers.get("hot", 0), warm=tiers.get("warm", 0), cold=tiers.get("cold", 0)
        ),
        handoffs=handoffs or 0,
        outbox=outbox,
        crm_provider=container.crm.provider,
        crm_label=container.crm.label,
        crm_fault=container.faults.crm_down,
        llm=container.llm_name,
        alerts=container.alerts.name,
        daily=_daily(lead_days, days),
    )


def _daily(rows: Sequence[Row[datetime, TierValue | None]], days: int) -> list[DayCount]:
    """Conversations started per Pakistan day, with the tier each one reached."""
    today = utcnow().astimezone(PAKISTAN).date()
    buckets = {
        today - timedelta(days=offset): DayCount(
            day=today - timedelta(days=offset), conversations=0, hot=0, warm=0, cold=0
        )
        for offset in range(days - 1, -1, -1)
    }
    for created_at, tier in rows:
        bucket = buckets.get(created_at.astimezone(PAKISTAN).date())
        if bucket is None:
            continue
        bucket.conversations += 1
        if tier in ("hot", "warm", "cold"):
            setattr(bucket, tier, getattr(bucket, tier) + 1)
    return list(buckets.values())


def _make_cursor(item: OutboxItem) -> str:
    """An opaque, URL-safe cursor: the row's position in (created_at, id) order."""
    raw = f"{item.created_at.isoformat()}|{item.id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _parse_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        stamp, _, raw_id = raw.partition("|")
        return datetime.fromisoformat(stamp), uuid.UUID(raw_id)
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise AppError(400, "bad_request", "The cursor is not valid.") from error


@router.get("/outbox", response_model=OutboxPage)
async def list_outbox(
    status: OutboxStatus | None = None,
    limit: int = Query(default=20, ge=1, le=MAX_PAGE),
    cursor: str | None = None,
    container: Container = Depends(get_container),
) -> OutboxPage:
    after = _parse_cursor(cursor)
    stmt = (
        select(OutboxItem, Lead.name)
        .join(Lead, Lead.conversation_id == OutboxItem.conversation_id, isouter=True)
        .order_by(OutboxItem.created_at.desc(), OutboxItem.id.desc())
        .limit(limit + 1)
    )
    if status:
        stmt = stmt.where(OutboxItem.status == status)
    if after:
        stamp, last_id = after
        stmt = stmt.where(
            (OutboxItem.created_at < stamp)
            | ((OutboxItem.created_at == stamp) & (OutboxItem.id < last_id))
        )
    async with container.sessions() as session:
        rows = (await session.execute(stmt)).all()
    items = [
        OutboxRow(
            id=item.id,
            kind=item.kind,
            ref=conversation_ref(item.conversation_id),
            lead_name=name,
            status=item.status,
            attempts=item.attempts,
            max_attempts=item.max_attempts,
            next_attempt_at=item.next_attempt_at if item.status == "pending" else None,
            last_error=item.last_error,
            created_at=item.created_at,
            updated_at=item.updated_at,
            completed_at=item.completed_at,
        )
        for item, name in rows[:limit]
    ]
    next_cursor = None
    if len(rows) > limit:
        next_cursor = _make_cursor(rows[limit - 1][0])
    return OutboxPage(items=items, next_cursor=next_cursor)


@router.post("/outbox/{item_id}/retry", response_model=OutboxRow)
async def retry_outbox(
    item_id: uuid.UUID, container: Container = Depends(get_container)
) -> OutboxRow:
    async with container.sessions() as session:
        current = await session.get(OutboxItem, item_id)
    if current is None:
        raise AppError(404, "not_found", "No outbox row with that id.")
    if current.status == "done":
        raise AppError(409, "conflict", "That write already reached the CRM.")
    if current.status == "in_flight":
        raise AppError(409, "conflict", "That write is running now. Check again in a minute.")
    row = await container.worker.retry_now(item_id, wait_seconds=RETRY_WAIT_SECONDS)
    if row is None:
        raise AppError(404, "not_found", "No outbox row with that id.")
    audit.info(
        "owner_retry",
        extra={
            "actor": "owner",
            "outbox_id": str(row.id),
            "kind": row.kind,
            "status_was": current.status,
        },
    )
    async with container.sessions() as session:
        name = await session.scalar(
            select(Lead.name).where(Lead.conversation_id == row.conversation_id)
        )
    return OutboxRow(
        id=row.id,
        kind=row.kind,
        ref=conversation_ref(row.conversation_id),
        lead_name=name,
        status=row.status,
        attempts=row.attempts,
        max_attempts=row.max_attempts,
        next_attempt_at=row.next_attempt_at,
        last_error=row.last_error,
        created_at=row.created_at,
        updated_at=row.updated_at,
        completed_at=row.completed_at,
    )


@router.post("/outbox/drain", response_model=DrainResult)
async def drain_outbox(container: Container = Depends(get_container)) -> DrainResult:
    report = await container.worker.drain()
    purged = await container.worker.purge(container.settings.retention_days)
    audit.info(
        "owner_drain",
        extra={"actor": "owner", "claimed": report.claimed, "done": report.done, "purged": purged},
    )
    return DrainResult(
        claimed=report.claimed,
        done=report.done,
        retrying=report.retrying,
        dead=report.dead,
        purged=purged,
    )


@router.get("/handoffs", response_model=list[HandoffRow])
async def list_handoffs(
    limit: int = Query(default=20, ge=1, le=MAX_PAGE), container: Container = Depends(get_container)
) -> list[HandoffRow]:
    stmt = (
        select(Handoff, Lead.name, Lead.phone_e164)
        .join(Lead, Lead.conversation_id == Handoff.conversation_id, isouter=True)
        .order_by(Handoff.created_at.desc())
        .limit(limit)
    )
    async with container.sessions() as session:
        rows = (await session.execute(stmt)).all()
    return [
        HandoffRow(
            id=handoff.id,
            ref=conversation_ref(handoff.conversation_id),
            reason=handoff.reason,
            summary=handoff.summary,
            name=name,
            phone=display_phone(phone) if phone else None,
            created_at=handoff.created_at,
        )
        for handoff, name, phone in rows
    ]


@router.get("/leads", response_model=list[LeadRow])
async def list_leads(
    limit: int = Query(default=20, ge=1, le=MAX_PAGE), container: Container = Depends(get_container)
) -> list[LeadRow]:
    stmt = (
        select(Lead, Conversation.channel)
        .join(Conversation, Conversation.id == Lead.conversation_id)
        .where(Lead.version > 0)
        .order_by(Lead.updated_at.desc())
        .limit(limit)
    )
    async with container.sessions() as session:
        rows = (await session.execute(stmt)).all()
    return [
        LeadRow(
            ref=conversation_ref(lead.conversation_id),
            name=lead.name,
            phone=display_phone(lead.phone_e164) if lead.phone_e164 else None,
            city=lead.city,
            score=lead.score,
            tier=lead.tier,
            status=lead.status,
            channel=channel,
            updated_at=lead.updated_at,
        )
        for lead, channel in rows
    ]


@router.get("/client-ip", response_model=ClientIpCheck)
async def check_client_ip(
    request: Request, container: Container = Depends(get_container)
) -> ClientIpCheck:
    """What the API sees of the caller, to set TRUSTED_PROXY_HOPS after a deploy.

    Call it from your own machine: `resolved` should be your public address.
    """
    header = request.headers.get("x-forwarded-for", "")
    return ClientIpCheck(
        socket_peer=request.client.host if request.client else "unknown",
        forwarded_for=[part.strip() for part in header.split(",") if part.strip()],
        trusted_proxy_hops=container.settings.trusted_proxy_hops,
        resolved=client_ip(request, container.settings.trusted_proxy_hops),
    )


@router.post("/faults/crm", response_model=FaultState)
async def set_crm_fault(
    body: FaultRequest, container: Container = Depends(get_container)
) -> FaultState:
    container.faults.crm_down = body.enabled
    audit.warning("owner_fault_switch", extra={"actor": "owner", "crm_down": body.enabled})
    return FaultState(crm_down=container.faults.crm_down)
