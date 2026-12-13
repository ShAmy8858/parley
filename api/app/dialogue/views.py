"""Response shapes for the lead record and the transcript, shared by REST and SSE."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Handoff, Lead, Message, OutboxItem
from app.domain.lead import COLLECTION_ORDER, Field
from app.domain.money import format_pkr
from app.domain.phone import display_phone
from app.domain.ref import conversation_ref

LABELS: dict[Field, str] = {
    Field.MONTHLY_BILL: "Monthly bill",
    Field.ROOF: "Roof",
    Field.PROPERTY: "Property",
    Field.CITY: "City",
    Field.TIMELINE: "Timeline",
    Field.NAME: "Name",
    Field.PHONE: "Phone",
}
TIMELINE_DISPLAY = {
    "within_1_month": "within 1 month",
    "1_3_months": "1 to 3 months",
    "3_6_months": "3 to 6 months",
    "later": "later",
}
CRMStatus = Literal["not_queued", "pending", "writing", "retrying", "written", "failed"]


class SourceView(BaseModel):
    message_id: uuid.UUID
    quote: str
    start: int
    end: int


class FieldView(BaseModel):
    name: str
    label: str
    value: str | int | None
    display: str | None
    source: SourceView | None


class EstimateView(BaseModel):
    system_kw: int
    monthly_units: int
    monthly_generation_kwh: int
    cost_pkr: int
    monthly_saving_pkr: int
    payback_years: float
    tariff_pkr_per_kwh: int
    assumptions: str


class ScoreLineView(BaseModel):
    rule: str
    points: int
    max_points: int


class ScoreView(BaseModel):
    score: int
    tier: Literal["hot", "warm", "cold"]
    lines: list[ScoreLineView]
    caps: list[str]


class CRMView(BaseModel):
    provider: str
    label: str
    status: CRMStatus
    attempts: int
    max_attempts: int
    next_attempt_at: datetime | None
    written_at: datetime | None
    contact_id: str | None
    deal_id: str | None


class ServiceAreaView(BaseModel):
    city: str
    in_area: bool | None


class HandoffView(BaseModel):
    reason: Literal["requested", "not_understood", "hot_lead"]
    created_at: datetime


class LeadView(BaseModel):
    conversation_id: uuid.UUID
    ref: str
    phase: str
    status: str
    fields: list[FieldView]
    captured: int
    total: int
    service_area: ServiceAreaView | None
    estimate: EstimateView | None
    score: ScoreView | None
    crm: CRMView
    handoff: HandoffView | None
    version: int


class MessageView(BaseModel):
    id: uuid.UUID
    role: Literal["visitor", "agent"]
    body: str
    created_at: datetime


class ConversationView(BaseModel):
    conversation_id: uuid.UUID
    messages: list[MessageView]
    lead: LeadView


def _value(lead: Lead, field: Field) -> str | int | None:
    if field is Field.PHONE:
        return lead.phone_e164
    value: str | int | None = getattr(lead, field.value)
    return value


def display_value(field: Field, value: str | int | None) -> str | None:
    """A field value as the record shows it: "PKR 45,000", "0300 1234567", "within 1 month"."""
    if value is None:
        return None
    if field is Field.MONTHLY_BILL and isinstance(value, int):
        return format_pkr(value)
    if field is Field.PHONE and isinstance(value, str):
        return display_phone(value)
    if field is Field.TIMELINE and isinstance(value, str):
        return TIMELINE_DISPLAY.get(value, value)
    return str(value)


def _crm_status(item: OutboxItem | None) -> CRMStatus:
    if item is None:
        return "not_queued"
    match item.status:
        case "done":
            return "written"
        case "dead":
            return "failed"
        case "in_flight":
            return "writing"
        case _:
            return "retrying" if item.attempts > 0 else "pending"


def build_lead_view(
    conversation: Conversation,
    lead: Lead,
    latest_sync: OutboxItem | None,
    handoff: Handoff | None,
    crm_provider: str,
    crm_label: str,
    default_max_attempts: int,
) -> LeadView:
    fields: list[FieldView] = []
    for field in COLLECTION_ORDER:
        value = _value(lead, field)
        source = (lead.sources or {}).get(field.value)
        fields.append(
            FieldView(
                name=field.value,
                label=LABELS[field],
                value=value,
                display=display_value(field, value),
                source=SourceView.model_validate(source) if source and value is not None else None,
            )
        )
    score = None
    if lead.score is not None and lead.tier and lead.score_lines:
        score = ScoreView(
            score=lead.score,
            tier=lead.tier,
            lines=[
                ScoreLineView.model_validate(line) for line in lead.score_lines.get("lines", [])
            ],
            caps=list(lead.score_lines.get("caps", [])),
        )
    crm = CRMView(
        provider=crm_provider,
        label=crm_label,
        status=_crm_status(latest_sync),
        attempts=latest_sync.attempts if latest_sync else 0,
        max_attempts=latest_sync.max_attempts if latest_sync else default_max_attempts,
        next_attempt_at=latest_sync.next_attempt_at
        if latest_sync and latest_sync.status == "pending"
        else None,
        written_at=lead.crm_written_at,
        contact_id=lead.crm_contact_id,
        deal_id=lead.crm_deal_id,
    )
    return LeadView(
        conversation_id=conversation.id,
        ref=conversation_ref(conversation.id),
        phase=conversation.phase,
        status=lead.status,
        fields=fields,
        captured=sum(1 for item in fields if item.value is not None),
        total=len(fields),
        service_area=ServiceAreaView(city=lead.city, in_area=lead.in_service_area)
        if lead.city
        else None,
        estimate=EstimateView.model_validate(lead.estimate) if lead.estimate else None,
        score=score,
        crm=crm,
        handoff=HandoffView(reason=handoff.reason, created_at=handoff.created_at)
        if handoff
        else None,
        version=lead.version,
    )


async def load_lead_view(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    crm_provider: str,
    crm_label: str,
    default_max_attempts: int,
) -> LeadView | None:
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        return None
    lead = await session.scalar(select(Lead).where(Lead.conversation_id == conversation_id))
    if lead is None:
        return None
    latest_sync = await session.scalar(
        select(OutboxItem)
        .where(OutboxItem.conversation_id == conversation_id, OutboxItem.kind == "crm_sync")
        .order_by(OutboxItem.created_at.desc(), OutboxItem.id.desc())
        .limit(1)
    )
    handoff = await session.scalar(
        select(Handoff)
        .where(Handoff.conversation_id == conversation_id)
        .order_by(Handoff.created_at.desc())
        .limit(1)
    )
    return build_lead_view(
        conversation, lead, latest_sync, handoff, crm_provider, crm_label, default_max_attempts
    )


async def load_messages(session: AsyncSession, conversation_id: uuid.UUID) -> list[MessageView]:
    rows = await session.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.seq)
    )
    return [
        MessageView(id=row.id, role=row.role, body=row.body, created_at=row.created_at)
        for row in rows
    ]
