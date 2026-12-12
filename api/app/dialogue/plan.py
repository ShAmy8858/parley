"""What the agent should say next, decided by code. A writer turns it into words."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.domain.lead import Field, LeadFields
from app.extraction.types import Language
from app.scoring.rules import Tier
from app.tools.estimate import Estimate


class Phase(StrEnum):
    GREET = "GREET"
    COLLECT = "COLLECT"
    ESTIMATE = "ESTIMATE"
    CONFIRM = "CONFIRM"
    HANDOFF = "HANDOFF"
    DONE = "DONE"


class HandoffReason(StrEnum):
    REQUESTED = "requested"
    NOT_UNDERSTOOD = "not_understood"
    HOT_LEAD = "hot_lead"


class ReplyKind(StrEnum):
    ASK = "ask"
    CLARIFY = "clarify"
    ESTIMATE = "estimate"
    CONFIRM = "confirm"
    CONFIRM_AGAIN = "confirm_again"
    ASK_CHANGE = "ask_change"
    DONE = "done"
    HANDOFF_ASK_PHONE = "handoff_ask_phone"
    HANDOFF = "handoff"
    CLOSED = "closed"
    UPDATED = "updated"


class Note(StrEnum):
    OUT_OF_AREA = "out_of_area"
    RENTED_ROOF = "rented_roof"


@dataclass(frozen=True, slots=True)
class ReplyPlan:
    kind: ReplyKind
    language: Language
    fields: LeadFields
    ask: Field | None = None
    acknowledged: tuple[Field, ...] = ()
    notes: tuple[Note, ...] = ()
    estimate: Estimate | None = None
    tier: Tier | None = None
    reason: HandoffReason | None = None
    question: str | None = None
    turn_index: int = 0
    extras: dict[str, str] = field(default_factory=dict)
