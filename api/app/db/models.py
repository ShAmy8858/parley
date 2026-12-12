from __future__ import annotations

import os
import time
import uuid
from datetime import UTC, datetime
from typing import Any, Literal, get_args

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> uuid.UUID:
    """UUID version 7: time-ordered, so ids sort by creation and index well."""
    millis = time.time_ns() // 1_000_000
    raw = bytearray(millis.to_bytes(6, "big") + os.urandom(10))
    raw[6] = (raw[6] & 0x0F) | 0x70
    raw[8] = (raw[8] & 0x3F) | 0x80
    return uuid.UUID(bytes=bytes(raw))


class UTCDateTime(TypeDecorator[datetime]):
    """Stores UTC; always returns an aware datetime, on Postgres and SQLite alike."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime given to a UTC column")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False
    )


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


PHASES = ("GREET", "COLLECT", "ESTIMATE", "CONFIRM", "HANDOFF", "DONE")
# Values a check constraint allows, typed so code that reads a column knows them too.
Channel = Literal["web", "telegram"]
Role = Literal["visitor", "agent"]
TierValue = Literal["hot", "warm", "cold"]
LeadStatus = Literal["collecting", "confirmed", "handed_off"]
OutboxKind = Literal["crm_sync", "handoff_alert"]
OutboxStatus = Literal["pending", "in_flight", "done", "dead"]
HandoffReasonValue = Literal["requested", "not_understood", "hot_lead"]

CHANNELS: tuple[str, ...] = get_args(Channel)
ROLES: tuple[str, ...] = get_args(Role)
ROOFS = ("own", "rented", "shared")
PROPERTIES = ("house", "shop", "office", "factory", "other")
TIMELINES = ("within_1_month", "1_3_months", "3_6_months", "later")
TIERS: tuple[str, ...] = get_args(TierValue)
LEAD_STATUSES: tuple[str, ...] = get_args(LeadStatus)
OUTBOX_KINDS: tuple[str, ...] = get_args(OutboxKind)
OUTBOX_STATUSES: tuple[str, ...] = get_args(OutboxStatus)
HANDOFF_REASONS: tuple[str, ...] = get_args(HandoffReasonValue)


class Conversation(TimestampMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("channel", "external_id", name="uq_conversations_channel_external"),
        CheckConstraint(_in("channel", CHANNELS), name="ck_conversations_channel"),
        CheckConstraint(_in("phase", PHASES), name="ck_conversations_phase"),
        CheckConstraint("misunderstood >= 0", name="ck_conversations_misunderstood"),
        Index("ix_conversations_updated_at", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    channel: Mapped[Channel] = mapped_column(String(16), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(64))
    phase: Mapped[str] = mapped_column(String(16), nullable=False, default="GREET")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    awaiting: Mapped[str | None] = mapped_column(String(32))
    misunderstood: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimate_shown: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    handoff_reason: Mapped[str | None] = mapped_column(String(24))
    handoff_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    turns: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    model_notice_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Message(TimestampMixin, Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint(
            "conversation_id", "external_id", name="uq_messages_conversation_external"
        ),
        UniqueConstraint("conversation_id", "seq", name="uq_messages_conversation_seq"),
        CheckConstraint(_in("role", ROLES), name="ck_messages_role"),
        CheckConstraint("seq >= 1", name="ck_messages_seq"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[Role] = mapped_column(String(16), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(64))
    meta: Mapped[dict[str, Any] | None] = mapped_column(JSONType)


class Lead(TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "monthly_bill_pkr IS NULL OR monthly_bill_pkr BETWEEN 500 AND 5000000",
            name="ck_leads_bill_range",
        ),
        CheckConstraint(
            f"roof_ownership IS NULL OR {_in('roof_ownership', ROOFS)}", name="ck_leads_roof"
        ),
        CheckConstraint(
            f"property_type IS NULL OR {_in('property_type', PROPERTIES)}", name="ck_leads_property"
        ),
        CheckConstraint(
            f"timeline IS NULL OR {_in('timeline', TIMELINES)}", name="ck_leads_timeline"
        ),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="ck_leads_score"),
        CheckConstraint(f"tier IS NULL OR {_in('tier', TIERS)}", name="ck_leads_tier"),
        CheckConstraint(_in("status", LEAD_STATUSES), name="ck_leads_status"),
        Index("ix_leads_phone_e164", "phone_e164"),
        Index("ix_leads_status_updated_at", "status", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    monthly_bill_pkr: Mapped[int | None] = mapped_column(Integer)
    roof_ownership: Mapped[str | None] = mapped_column(String(16))
    property_type: Mapped[str | None] = mapped_column(String(16))
    city: Mapped[str | None] = mapped_column(String(64))
    in_service_area: Mapped[bool | None] = mapped_column(Boolean)
    timeline: Mapped[str | None] = mapped_column(String(16))
    name: Mapped[str | None] = mapped_column(String(60))
    phone_e164: Mapped[str | None] = mapped_column(String(16))
    # field name -> {"message_id", "quote", "start", "end"}: where each value came from.
    sources: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    estimate: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    score: Mapped[int | None] = mapped_column(Integer)
    tier: Mapped[TierValue | None] = mapped_column(String(8))
    score_lines: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    status: Mapped[LeadStatus] = mapped_column(String(16), nullable=False, default="collecting")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    crm_contact_id: Mapped[str | None] = mapped_column(String(64))
    crm_deal_id: Mapped[str | None] = mapped_column(String(64))
    crm_note_id: Mapped[str | None] = mapped_column(String(64))
    crm_written_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class OutboxItem(TimestampMixin, Base):
    __tablename__ = "outbox"
    __table_args__ = (
        CheckConstraint(_in("kind", OUTBOX_KINDS), name="ck_outbox_kind"),
        CheckConstraint(_in("status", OUTBOX_STATUSES), name="ck_outbox_status"),
        CheckConstraint("attempts >= 0 AND max_attempts >= 1", name="ck_outbox_attempts"),
        Index("ix_outbox_status_next_attempt_at", "status", "next_attempt_at"),
        Index("ix_outbox_conversation_id", "conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[OutboxKind] = mapped_column(String(24), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    status: Mapped[OutboxStatus] = mapped_column(String(16), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_error: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class Handoff(TimestampMixin, Base):
    __tablename__ = "handoffs"
    __table_args__ = (
        CheckConstraint(_in("reason", HANDOFF_REASONS), name="ck_handoffs_reason"),
        Index("ix_handoffs_conversation_id", "conversation_id"),
        Index("ix_handoffs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    reason: Mapped[HandoffReasonValue] = mapped_column(String(24), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
