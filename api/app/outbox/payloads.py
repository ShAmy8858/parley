"""Snapshots written to the outbox in the same transaction as the lead."""

from __future__ import annotations

import html
from collections.abc import Sequence
from datetime import datetime

from app.alerts.sinks import Alert
from app.crm.base import CRMContact, CRMDeal, CRMNote, CRMSyncPayload
from app.db.models import Conversation, Lead, Message
from app.dialogue.plan import HandoffReason
from app.domain.money import format_pkr
from app.domain.phone import display_phone
from app.domain.ref import conversation_ref

BUSINESS = "Roshni Solar"

ROOF_LABEL = {"own": "owns the roof", "rented": "rented building", "shared": "shared roof"}
TIMELINE_LABEL = {
    "within_1_month": "within a month",
    "1_3_months": "in 1 to 3 months",
    "3_6_months": "in 3 to 6 months",
    "later": "later or exploring",
}
REASON_LABEL = {
    HandoffReason.HOT_LEAD: "Hot lead",
    HandoffReason.REQUESTED: "Visitor asked for a person",
    HandoffReason.NOT_UNDERSTOOD: "Agent could not understand the visitor",
}


def lead_summary(lead: Lead) -> str:
    parts: list[str] = []
    if lead.monthly_bill_pkr is not None:
        parts.append(f"bill {format_pkr(lead.monthly_bill_pkr)} a month")
    if lead.roof_ownership:
        parts.append(ROOF_LABEL[lead.roof_ownership])
    if lead.property_type:
        place = f"{lead.property_type} in {lead.city}" if lead.city else lead.property_type
        parts.append(place)
    elif lead.city:
        parts.append(lead.city)
    if lead.timeline:
        parts.append(f"installing {TIMELINE_LABEL[lead.timeline]}")
    if lead.score is not None and lead.tier:
        parts.append(f"score {lead.score} ({lead.tier})")
    return ", ".join(parts)


def _estimate_text(lead: Lead) -> str | None:
    estimate = lead.estimate
    if not estimate:
        return None
    return (
        f"{estimate['system_kw']} kW, about {format_pkr(int(estimate['cost_pkr']))}, payback about "
        f"{estimate['payback_years']} years (rough)"
    )


def build_crm_payload(
    conversation: Conversation, lead: Lead, messages: Sequence[Message], now: datetime
) -> CRMSyncPayload:
    if not lead.phone_e164:
        raise ValueError("a CRM write needs a phone number")
    ref = conversation_ref(conversation.id)
    first, _, last = (lead.name or "").partition(" ")
    contact = CRMContact(
        phone_e164=lead.phone_e164,
        firstname=first or None,
        lastname=last or None,
        city=lead.city,
    )
    estimate = _estimate_text(lead)
    description_parts = [lead_summary(lead)]
    if estimate:
        description_parts.append(f"Estimate: {estimate}.")
    description_parts.append(f"Parley ref {ref}, {conversation.channel}.")
    deal = CRMDeal(
        name=f"{BUSINESS}: {lead.name or display_phone(lead.phone_e164)} ({ref})",
        tier=(lead.tier or "cold"),
        amount_pkr=int(lead.estimate["cost_pkr"]) if lead.estimate else None,
        description=" ".join(description_parts),
    )
    lines = [
        f"<p><strong>Parley transcript</strong>, ref {html.escape(ref)}, "
        f"via {html.escape(conversation.channel)}</p>",
        f"<p><strong>Lead:</strong> {html.escape(lead.name or 'No name given')}, "
        f"{html.escape(display_phone(lead.phone_e164))}. {html.escape(lead_summary(lead))}.</p>",
    ]
    if estimate:
        lines.append(f"<p><strong>Estimate:</strong> {html.escape(estimate)}.</p>")
    for message in messages:
        speaker = "Visitor" if message.role == "visitor" else "Agent"
        body = html.escape(message.body).replace("\n", "<br>")
        lines.append(f"<p><strong>{speaker}:</strong> {body}</p>")
    note = CRMNote(html="".join(lines), timestamp=now.isoformat())
    return CRMSyncPayload(ref=ref, contact=contact, deal=deal, note=note)


def build_handoff_alert(
    conversation: Conversation, lead: Lead, reason: HandoffReason, admin_url: str
) -> Alert:
    ref = conversation_ref(conversation.id)
    who = lead.name or "Visitor"
    phone = display_phone(lead.phone_e164) if lead.phone_e164 else "no number given"
    lines = [
        f"{who}, {phone}, ref {ref} via {conversation.channel}.",
        lead_summary(lead) or "No details captured yet.",
    ]
    estimate = _estimate_text(lead)
    if estimate:
        lines.append(f"Estimate: {estimate}.")
    if reason is HandoffReason.HOT_LEAD:
        lines.append("Call today.")
    return Alert(title=f"{REASON_LABEL[reason]}: {who}", lines=tuple(lines), link=admin_url)


def alert_to_payload(alert: Alert) -> dict[str, object]:
    return {"title": alert.title, "lines": list(alert.lines), "link": alert.link}


def alert_from_payload(payload: dict[str, object]) -> Alert:
    lines = payload.get("lines")
    link = payload.get("link")
    return Alert(
        title=str(payload["title"]),
        lines=tuple(str(line) for line in lines) if isinstance(lines, list) else (),
        link=str(link) if link else None,
    )
