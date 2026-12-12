from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.domain.lead import Field


class Intent(StrEnum):
    PROVIDE_INFO = "provide_info"
    AFFIRM = "affirm"
    DENY = "deny"
    ASK_QUESTION = "ask_question"
    REQUEST_HUMAN = "request_human"
    GREETING = "greeting"
    OTHER = "other"


class Language(StrEnum):
    EN = "en"
    ROMAN_UR = "roman_ur"


@dataclass(frozen=True, slots=True)
class Evidence:
    """One field value and the exact words of the message it came from."""

    field: Field
    value: object
    quote: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Usage:
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


@dataclass(frozen=True, slots=True)
class Extraction:
    evidence: tuple[Evidence, ...]
    intent: Intent
    language: Language | None
    question: str | None
    extractor: str
    usage: tuple[Usage, ...] = field(default=())
    model_unavailable: bool = False

    def values(self) -> dict[Field, object]:
        return {item.field: item.value for item in self.evidence}

    def has(self, wanted: Field) -> bool:
        return any(item.field is wanted for item in self.evidence)
