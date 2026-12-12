"""One conversational turn, end to end, for any channel.

Three short transactions with the model calls between them, so no database lock is
held while a model thinks:

1. store the visitor's message;
2. merge the extracted fields, step the state machine, and write the lead, the outbox
   rows and any handoff together;
3. store the agent's reply with a trace of how it was produced.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ratelimit import RateLimiter
from app.db.models import Conversation, Lead, Message, utcnow
from app.db.session import SessionFactory
from app.dialogue.fsm import Decision, DialogueState, SyncLead, Turn, step
from app.dialogue.plan import HandoffReason, Phase
from app.dialogue.replies import GREETING
from app.dialogue.views import LeadView, load_lead_view
from app.dialogue.writer import Chunk, Final, Replace, ReplyWriter
from app.domain.lead import Field, LeadFields, PropertyType, RoofOwnership, Timeline
from app.domain.phone import normalize_phone
from app.extraction.hybrid import HybridExtractor
from app.extraction.types import Evidence, Extraction, Language
from app.outbox.payloads import build_crm_payload
from app.outbox.queue import enqueue
from app.tools.callback import request_callback

NOTICES = {
    "model_unavailable": (
        "The language model is not answering right now, so Parley is using its rule-based "
        "fallback. It understands less: short, plain answers work best."
    ),
    "demo_quota_reached": (
        "Today's free model quota for this demo is used up, so Parley is using its rule-based "
        "fallback. It understands less: short, plain answers work best."
    ),
}


@dataclass(frozen=True, slots=True)
class InboundMessage:
    """What every channel hands the engine."""

    channel: Literal["web", "telegram"]
    text: str
    conversation_id: uuid.UUID | None = None
    external_conversation_id: str | None = None
    external_message_id: str | None = None
    contact_phone: str | None = None


@dataclass(frozen=True, slots=True)
class MetaEvent:
    conversation_id: uuid.UUID
    visitor_message_id: uuid.UUID
    created: bool
    greeting: str | None


@dataclass(frozen=True, slots=True)
class LeadEvent:
    lead: LeadView
    new_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TokenEvent:
    text: str


@dataclass(frozen=True, slots=True)
class ReplaceEvent:
    text: str


@dataclass(frozen=True, slots=True)
class NoticeEvent:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class DoneEvent:
    agent_message_id: uuid.UUID
    phase: str
    reply: str
    lead: LeadView
    awaiting: str | None


EngineEvent = MetaEvent | LeadEvent | TokenEvent | ReplaceEvent | NoticeEvent | DoneEvent


class ConversationNotFound(Exception):
    pass


class DuplicateMessage(Exception):
    """The channel delivered the same message twice (Telegram retries webhooks)."""


class LLMBudget:
    """A global daily ceiling on model calls, so one visitor cannot spend the free quota."""

    def __init__(self, limiter: RateLimiter, daily_limit: int) -> None:
        self._limiter = limiter
        self._daily_limit = daily_limit

    async def take(self, calls: int) -> bool:
        result = await self._limiter.hit("llm:calls", self._daily_limit, 86_400, amount=calls)
        return result.allowed


def state_from(conversation: Conversation, lead: Lead) -> DialogueState:
    return DialogueState(
        phase=Phase(conversation.phase),
        fields=LeadFields(
            monthly_bill_pkr=lead.monthly_bill_pkr,
            roof_ownership=RoofOwnership(lead.roof_ownership) if lead.roof_ownership else None,
            property_type=PropertyType(lead.property_type) if lead.property_type else None,
            city=lead.city,
            timeline=Timeline(lead.timeline) if lead.timeline else None,
            name=lead.name,
            phone=lead.phone_e164,
        ),
        awaiting=Field(conversation.awaiting) if conversation.awaiting else None,
        misunderstood=conversation.misunderstood,
        estimate_shown=conversation.estimate_shown,
        handoff_reason=HandoffReason(conversation.handoff_reason)
        if conversation.handoff_reason
        else None,
        handoff_sent=conversation.handoff_sent,
        language=Language(conversation.language),
        turns=conversation.turns,
    )


def apply_state(conversation: Conversation, lead: Lead, state: DialogueState) -> None:
    conversation.phase = state.phase.value
    conversation.awaiting = state.awaiting.value if state.awaiting else None
    conversation.misunderstood = state.misunderstood
    conversation.estimate_shown = state.estimate_shown
    conversation.handoff_reason = state.handoff_reason.value if state.handoff_reason else None
    conversation.handoff_sent = state.handoff_sent
    conversation.language = state.language.value
    conversation.turns = state.turns
    fields = state.fields
    lead.monthly_bill_pkr = fields.monthly_bill_pkr
    lead.roof_ownership = fields.roof_ownership.value if fields.roof_ownership else None
    lead.property_type = fields.property_type.value if fields.property_type else None
    lead.city = fields.city
    lead.timeline = fields.timeline.value if fields.timeline else None
    lead.name = fields.name
    lead.phone_e164 = fields.phone
    if state.phase is Phase.HANDOFF and state.handoff_sent:
        lead.status = "handed_off"
    elif state.phase is Phase.DONE:
        lead.status = "confirmed"


def _next_seq(conversation: Conversation) -> int:
    conversation.message_count += 1
    return conversation.message_count


def _with_contact(extraction: Extraction, inbound: InboundMessage) -> Extraction:
    """A phone shared with Telegram's contact button is evidence quoted from the message."""
    phone = normalize_phone(inbound.contact_phone or "")
    if not phone:
        return extraction
    evidence = tuple(item for item in extraction.evidence if item.field is not Field.PHONE)
    shared = Evidence(Field.PHONE, phone, inbound.text, 0, len(inbound.text))
    return replace(extraction, evidence=(*evidence, shared))


class Engine:
    def __init__(
        self,
        sessions: SessionFactory,
        extractor: HybridExtractor,
        writer: ReplyWriter,
        budget: LLMBudget,
        *,
        crm_provider: str,
        crm_label: str,
        max_attempts: int,
        admin_url: str,
        on_outbox: Callable[[], None],
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._sessions = sessions
        self._extractor = extractor
        self._writer = writer
        self._budget = budget
        self._crm_provider = crm_provider
        self._crm_label = crm_label
        self._max_attempts = max_attempts
        self._admin_url = admin_url
        self._on_outbox = on_outbox
        self._clock = clock

    async def lead_view(self, session: AsyncSession, conversation_id: uuid.UUID) -> LeadView | None:
        return await load_lead_view(
            session, conversation_id, self._crm_provider, self._crm_label, self._max_attempts
        )

    async def handle(self, inbound: InboundMessage) -> AsyncIterator[EngineEvent]:
        started = time.perf_counter()
        conversation_id, message_id, created, awaiting = await self._receive(inbound)
        yield MetaEvent(conversation_id, message_id, created, GREETING if created else None)

        budget_spent = False
        allow_model = self._extractor.has_model
        if allow_model:
            allow_model = await self._budget.take(2)
            budget_spent = not allow_model
        extraction = await self._extractor.extract(inbound.text, awaiting, allow_model=allow_model)
        if inbound.contact_phone:
            extraction = _with_contact(extraction, inbound)

        decision, lead, notice = await self._apply(
            conversation_id, message_id, extraction, budget_spent=budget_spent
        )
        yield LeadEvent(lead, tuple(item.field.value for item in extraction.evidence))
        if notice:
            yield NoticeEvent(notice, NOTICES[notice])

        final: Final | None = None
        writer_may_use_model = allow_model and not extraction.model_unavailable
        async for piece in self._writer.write(
            decision.reply, inbound.text, allow_model=writer_may_use_model
        ):
            if isinstance(piece, Chunk):
                yield TokenEvent(piece.text)
            elif isinstance(piece, Replace):
                yield ReplaceEvent(piece.text)
            else:
                final = piece
        assert final is not None, "the writer always ends with Final"

        trace: dict[str, Any] = {
            "extractor": extraction.extractor,
            "intent": extraction.intent.value,
            "fields": [item.field.value for item in extraction.evidence],
            "writer": final.writer,
            "reply_kind": decision.reply.kind.value,
            "fsm": {"to": decision.state.phase.value},
            "actions": [type(action).__name__ for action in decision.actions],
            "usage": [asdict(usage) for usage in extraction.usage]
            + ([asdict(final.usage)] if final.usage else []),
            "latency_ms": round((time.perf_counter() - started) * 1000),
        }
        if final.rejected_reason:
            trace["reply_rejected"] = final.rejected_reason
        agent_message_id = await self._record_reply(conversation_id, final.text, trace)
        if decision.actions:
            self._on_outbox()

        async with self._sessions() as session:
            view = await self.lead_view(session, conversation_id)
        assert view is not None
        yield DoneEvent(
            agent_message_id,
            decision.state.phase.value,
            final.text,
            view,
            decision.state.awaiting.value if decision.state.awaiting else None,
        )

    async def _receive(
        self, inbound: InboundMessage
    ) -> tuple[uuid.UUID, uuid.UUID, bool, Field | None]:
        async with self._sessions.begin() as session:
            conversation: Conversation | None = None
            created = False
            if inbound.conversation_id is not None:
                conversation = await session.get(
                    Conversation, inbound.conversation_id, with_for_update=True
                )
                if conversation is None:
                    raise ConversationNotFound
            elif inbound.external_conversation_id is not None:
                conversation = await session.scalar(
                    select(Conversation)
                    .where(
                        Conversation.channel == inbound.channel,
                        Conversation.external_id == inbound.external_conversation_id,
                    )
                    .with_for_update()
                )
            if conversation is None:
                conversation = await self._create(session, inbound)
                created = True
            if inbound.external_message_id is not None:
                duplicate = await session.scalar(
                    select(Message.id).where(
                        Message.conversation_id == conversation.id,
                        Message.external_id == inbound.external_message_id,
                    )
                )
                if duplicate is not None:
                    raise DuplicateMessage
            message = Message(
                conversation_id=conversation.id,
                seq=_next_seq(conversation),
                role="visitor",
                body=inbound.text,
                external_id=inbound.external_message_id,
            )
            session.add(message)
            await session.flush()
            awaiting = Field(conversation.awaiting) if conversation.awaiting else None
            return conversation.id, message.id, created, awaiting

    async def _create(self, session: AsyncSession, inbound: InboundMessage) -> Conversation:
        conversation = Conversation(
            channel=inbound.channel,
            external_id=inbound.external_conversation_id,
            phase=Phase.GREET.value,
            awaiting=Field.MONTHLY_BILL.value,
            language=Language.EN.value,
            message_count=0,
        )
        session.add(conversation)
        await session.flush()
        session.add(Lead(conversation_id=conversation.id, sources={}))
        session.add(
            Message(
                conversation_id=conversation.id,
                seq=_next_seq(conversation),
                role="agent",
                body=GREETING,
                meta={"writer": "template", "reply_kind": "greeting"},
            )
        )
        return conversation

    async def start(self, inbound: InboundMessage) -> tuple[uuid.UUID, str]:
        """Open a conversation without a visitor message (Telegram's /start)."""
        async with self._sessions.begin() as session:
            existing = None
            if inbound.external_conversation_id is not None:
                existing = await session.scalar(
                    select(Conversation).where(
                        Conversation.channel == inbound.channel,
                        Conversation.external_id == inbound.external_conversation_id,
                    )
                )
            if existing is not None:
                last = await session.scalar(
                    select(Message.body)
                    .where(Message.conversation_id == existing.id, Message.role == "agent")
                    .order_by(Message.seq.desc())
                    .limit(1)
                )
                return existing.id, last or GREETING
            conversation = await self._create(session, inbound)
            return conversation.id, GREETING

    async def _apply(
        self,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        extraction: Extraction,
        *,
        budget_spent: bool,
    ) -> tuple[Decision, LeadView, str | None]:
        now = self._clock()
        async with self._sessions.begin() as session:
            conversation = await session.get(Conversation, conversation_id, with_for_update=True)
            lead = await session.scalar(
                select(Lead).where(Lead.conversation_id == conversation_id).with_for_update()
            )
            assert conversation is not None and lead is not None

            turn = Turn(
                values=extraction.values(),
                intent=extraction.intent,
                language=extraction.language,
                question=extraction.question,
            )
            decision = step(state_from(conversation, lead), turn)
            apply_state(conversation, lead, decision.state)

            if extraction.evidence:
                sources = dict(lead.sources or {})
                for item in extraction.evidence:
                    sources[item.field.value] = {
                        "message_id": str(message_id),
                        "quote": item.quote,
                        "start": item.start,
                        "end": item.end,
                    }
                lead.sources = sources
            if decision.service_area is not None:
                lead.city = decision.service_area.city
                lead.in_service_area = decision.service_area.in_area
            if decision.estimate is not None:
                lead.estimate = asdict(decision.estimate)
            if decision.score is not None:
                lead.score = decision.score.score
                lead.tier = decision.score.tier.value
                lead.score_lines = {
                    "lines": [asdict(line) for line in decision.score.lines],
                    "caps": list(decision.score.caps),
                }
            if extraction.evidence or decision.actions:
                lead.version += 1

            notice: str | None = None
            if (
                extraction.model_unavailable or budget_spent
            ) and not conversation.model_notice_sent:
                conversation.model_notice_sent = True
                notice = "demo_quota_reached" if budget_spent else "model_unavailable"

            await session.flush()
            for action in decision.actions:
                if isinstance(action, SyncLead):
                    await self._enqueue_sync(session, conversation, lead, now)
                else:
                    await request_callback(
                        session,
                        conversation,
                        lead,
                        action.reason,
                        admin_url=self._admin_url,
                        max_attempts=self._max_attempts,
                        now=now,
                    )
            await session.flush()
            view = await self.lead_view(session, conversation_id)
            assert view is not None
            return decision, view, notice

    async def _enqueue_sync(
        self, session: AsyncSession, conversation: Conversation, lead: Lead, now: datetime
    ) -> None:
        if not lead.phone_e164:
            return
        messages = (
            await session.scalars(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(Message.seq)
            )
        ).all()
        payload = build_crm_payload(conversation, lead, messages, now)
        await enqueue(
            session,
            kind="crm_sync",
            key=f"crm:{conversation.id}:v{lead.version}",
            conversation_id=conversation.id,
            payload=payload.model_dump(mode="json"),
            max_attempts=self._max_attempts,
            now=now,
        )

    async def _record_reply(
        self, conversation_id: uuid.UUID, text: str, trace: dict[str, Any]
    ) -> uuid.UUID:
        async with self._sessions.begin() as session:
            conversation = await session.get(Conversation, conversation_id, with_for_update=True)
            assert conversation is not None
            message = Message(
                conversation_id=conversation_id,
                seq=_next_seq(conversation),
                role="agent",
                body=text,
                meta=trace,
            )
            session.add(message)
            await session.flush()
            return message.id
