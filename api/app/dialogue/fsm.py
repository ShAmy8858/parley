"""The dialogue state machine. Pure: no I/O, no clock, no model.

GREET -> COLLECT -> ESTIMATE -> COLLECT -> CONFIRM -> DONE, with HANDOFF reachable from
any of them. `step` takes the state and what the extractor found in one message, and
returns the next state, what to say, and the side effects for the engine to run.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from app.dialogue.plan import HandoffReason, Note, Phase, ReplyKind, ReplyPlan
from app.domain.lead import (
    COLLECTION_ORDER,
    ESTIMATE_AFTER,
    Field,
    LeadFields,
    PropertyType,
    RoofOwnership,
)
from app.extraction.types import Intent, Language
from app.scoring.rules import ScoreResult, Tier, score_lead
from app.tools.estimate import Estimate, estimate_system
from app.tools.service_area import ServiceArea, lookup_service_area

MAX_MISUNDERSTOOD = 2


@dataclass(frozen=True, slots=True)
class DialogueState:
    phase: Phase = Phase.GREET
    fields: LeadFields = field(default_factory=LeadFields)
    awaiting: Field | None = Field.MONTHLY_BILL  # the greeting asks for the bill
    misunderstood: int = 0
    estimate_shown: bool = False
    handoff_reason: HandoffReason | None = None
    handoff_sent: bool = False
    language: Language = Language.EN
    turns: int = 0


@dataclass(frozen=True, slots=True)
class Turn:
    values: Mapping[Field, object]
    intent: Intent
    language: Language | None = None
    question: str | None = None


@dataclass(frozen=True, slots=True)
class SyncLead:
    """Queue a CRM write of the lead as it stands."""


@dataclass(frozen=True, slots=True)
class RequestCallback:
    """Record a handoff and alert the sales team."""

    reason: HandoffReason


Action = SyncLead | RequestCallback


@dataclass(frozen=True, slots=True)
class Decision:
    state: DialogueState
    reply: ReplyPlan
    actions: tuple[Action, ...] = ()
    estimate: Estimate | None = None
    score: ScoreResult | None = None
    service_area: ServiceArea | None = None


@dataclass(frozen=True, slots=True)
class _Ctx:
    before: DialogueState
    base: DialogueState
    new: tuple[Field, ...]
    notes: tuple[Note, ...]
    area: ServiceArea | None
    turn: Turn

    def plan(
        self,
        kind: ReplyKind,
        *,
        ask: Field | None = None,
        estimate: Estimate | None = None,
        tier: Tier | None = None,
        reason: HandoffReason | None = None,
        question: str | None = None,
    ) -> ReplyPlan:
        return ReplyPlan(
            kind=kind,
            language=self.base.language,
            fields=self.base.fields,
            ask=ask,
            acknowledged=self.new,
            notes=self.notes,
            estimate=estimate,
            tier=tier,
            reason=reason,
            question=question,
            turn_index=self.base.turns,
        )

    def decide(
        self,
        state: DialogueState,
        reply: ReplyPlan,
        *,
        actions: tuple[Action, ...] = (),
        score: ScoreResult | None = None,
    ) -> Decision:
        return Decision(
            state=state,
            reply=reply,
            actions=actions,
            estimate=_estimate(state),
            score=score,
            service_area=self.area,
        )

    def score(self) -> ScoreResult:
        return score_lead(self.base.fields, self.area.in_area if self.area else None)


def _estimate(state: DialogueState) -> Estimate | None:
    fields = state.fields
    if not state.estimate_shown or fields.monthly_bill_pkr is None:
        return None
    return estimate_system(fields.monthly_bill_pkr, fields.property_type or PropertyType.HOUSE)


def _notes(values: Mapping[Field, object], area: ServiceArea | None) -> tuple[Note, ...]:
    notes: list[Note] = []
    if Field.CITY in values and area is not None and area.in_area is False:
        notes.append(Note.OUT_OF_AREA)
    if values.get(Field.ROOF) is RoofOwnership.RENTED:
        notes.append(Note.RENTED_ROOF)
    return tuple(notes)


def step(state: DialogueState, turn: Turn) -> Decision:
    fields = state.fields.with_values(turn.values)
    new = tuple(item for item in COLLECTION_ORDER if item in turn.values)
    area = lookup_service_area(fields.city) if fields.city else None
    base = replace(
        state,
        fields=fields,
        language=turn.language or state.language,
        turns=state.turns + 1,
    )
    ctx = _Ctx(state, base, new, _notes(turn.values, area), area, turn)

    if state.phase is Phase.HANDOFF and state.handoff_sent:
        return _after_close(ctx)
    if turn.intent is Intent.REQUEST_HUMAN:
        return _start_handoff(ctx, HandoffReason.REQUESTED)
    if state.phase is Phase.DONE:
        return _after_close(ctx)
    if state.phase is Phase.HANDOFF:
        return _handoff_waiting_for_phone(ctx)
    if state.phase is Phase.CONFIRM:
        return _confirm(ctx)
    return _collect(ctx)


def _collect(ctx: _Ctx) -> Decision:
    before, base, turn = ctx.before, ctx.base, ctx.turn
    understood = (
        bool(ctx.new)
        or turn.intent in (Intent.GREETING, Intent.ASK_QUESTION)
        or before.phase is Phase.GREET
    )
    if not understood:
        misses = before.misunderstood + 1
        if misses >= MAX_MISUNDERSTOOD:
            return _start_handoff(ctx, HandoffReason.NOT_UNDERSTOOD)
        ask = before.awaiting or base.fields.missing()[0]
        state = replace(base, phase=Phase.COLLECT, awaiting=ask, misunderstood=misses)
        return ctx.decide(state, ctx.plan(ReplyKind.CLARIFY, ask=ask))

    base = replace(base, misunderstood=0)
    missing = base.fields.missing()
    question = turn.question if turn.intent is Intent.ASK_QUESTION or turn.question else None

    if not missing:
        state = replace(base, phase=Phase.CONFIRM, awaiting=None, estimate_shown=True)
        estimate = _estimate(state)
        return ctx.decide(state, ctx.plan(ReplyKind.CONFIRM, estimate=estimate, question=question))

    ask = missing[0]
    if base.fields.captured() >= ESTIMATE_AFTER and not before.estimate_shown:
        state = replace(base, phase=Phase.ESTIMATE, awaiting=ask, estimate_shown=True)
        reply = ctx.plan(ReplyKind.ESTIMATE, ask=ask, estimate=_estimate(state), question=question)
        return ctx.decide(state, reply)

    state = replace(base, phase=Phase.COLLECT, awaiting=ask)
    return ctx.decide(state, ctx.plan(ReplyKind.ASK, ask=ask, question=question))


def _confirm(ctx: _Ctx) -> Decision:
    before, base, turn = ctx.before, ctx.base, ctx.turn
    if ctx.new:
        state = replace(base, misunderstood=0, awaiting=None)
        return ctx.decide(state, ctx.plan(ReplyKind.CONFIRM))
    if turn.intent is Intent.AFFIRM:
        score = ctx.score()
        if score.tier is Tier.HOT:
            state = replace(
                base,
                phase=Phase.HANDOFF,
                handoff_reason=HandoffReason.HOT_LEAD,
                handoff_sent=True,
                awaiting=None,
                misunderstood=0,
            )
            reply = ctx.plan(ReplyKind.HANDOFF, reason=HandoffReason.HOT_LEAD, tier=score.tier)
            actions = (SyncLead(), RequestCallback(HandoffReason.HOT_LEAD))
            return ctx.decide(state, reply, actions=actions, score=score)
        state = replace(base, phase=Phase.DONE, awaiting=None, misunderstood=0)
        return ctx.decide(
            state, ctx.plan(ReplyKind.DONE, tier=score.tier), actions=(SyncLead(),), score=score
        )
    if turn.intent is Intent.DENY:
        state = replace(base, misunderstood=0)
        return ctx.decide(state, ctx.plan(ReplyKind.ASK_CHANGE))
    if turn.intent is Intent.ASK_QUESTION:
        state = replace(base, misunderstood=0)
        return ctx.decide(state, ctx.plan(ReplyKind.CONFIRM_AGAIN, question=turn.question))
    misses = before.misunderstood + 1
    if misses >= MAX_MISUNDERSTOOD:
        return _start_handoff(ctx, HandoffReason.NOT_UNDERSTOOD)
    return ctx.decide(replace(base, misunderstood=misses), ctx.plan(ReplyKind.CONFIRM_AGAIN))


def _complete_handoff(ctx: _Ctx, reason: HandoffReason) -> Decision:
    state = replace(
        ctx.base,
        phase=Phase.HANDOFF,
        handoff_reason=reason,
        handoff_sent=True,
        awaiting=None,
        misunderstood=0,
    )
    score = ctx.score()
    actions: tuple[Action, ...] = (
        (SyncLead(), RequestCallback(reason)) if state.fields.phone else (RequestCallback(reason),)
    )
    return ctx.decide(
        state, ctx.plan(ReplyKind.HANDOFF, reason=reason), actions=actions, score=score
    )


def _start_handoff(ctx: _Ctx, reason: HandoffReason) -> Decision:
    if ctx.base.fields.phone:
        return _complete_handoff(ctx, reason)
    state = replace(
        ctx.base,
        phase=Phase.HANDOFF,
        handoff_reason=reason,
        handoff_sent=False,
        awaiting=Field.PHONE,
        misunderstood=0,
    )
    return ctx.decide(state, ctx.plan(ReplyKind.HANDOFF_ASK_PHONE, reason=reason, ask=Field.PHONE))


def _handoff_waiting_for_phone(ctx: _Ctx) -> Decision:
    before, base = ctx.before, ctx.base
    reason = before.handoff_reason or HandoffReason.REQUESTED
    if base.fields.phone:
        return _complete_handoff(ctx, reason)
    if ctx.new:
        state = replace(base, misunderstood=0)
        return ctx.decide(
            state, ctx.plan(ReplyKind.HANDOFF_ASK_PHONE, reason=reason, ask=Field.PHONE)
        )
    misses = before.misunderstood + 1
    if misses >= MAX_MISUNDERSTOOD:
        # No number after two tries: hand over the conversation itself.
        return _complete_handoff(ctx, reason)
    state = replace(base, misunderstood=misses)
    return ctx.decide(state, ctx.plan(ReplyKind.CLARIFY, ask=Field.PHONE, reason=reason))


def _after_close(ctx: _Ctx) -> Decision:
    base = ctx.base
    if ctx.new:
        score = ctx.score()
        actions: tuple[Action, ...] = (SyncLead(),) if base.fields.phone else ()
        return ctx.decide(base, ctx.plan(ReplyKind.UPDATED), actions=actions, score=score)
    return ctx.decide(base, ctx.plan(ReplyKind.CLOSED, question=ctx.turn.question))


def initial_state(language: Language = Language.EN) -> DialogueState:
    return DialogueState(language=language)


__all__ = [
    "Action",
    "Decision",
    "DialogueState",
    "RequestCallback",
    "SyncLead",
    "Turn",
    "initial_state",
    "step",
]
