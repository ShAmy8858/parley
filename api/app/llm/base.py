"""The one interface every language model sits behind."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel

from app.extraction.types import Usage

Purpose = Literal["extract", "reply"]
M = TypeVar("M", bound=BaseModel)


class LLMError(Exception):
    """One provider failed for one call."""

    def __init__(self, provider: str, message: str, *, rate_limited: bool = False) -> None:
        super().__init__(f"{provider}: {message}")
        self.provider = provider
        self.rate_limited = rate_limited


class LLMUnavailable(Exception):
    """Every provider failed. The caller falls back to rules and templates."""

    def __init__(self, errors: list[LLMError]) -> None:
        super().__init__("; ".join(str(error) for error in errors) or "no provider configured")
        self.errors = errors

    @property
    def rate_limited(self) -> bool:
        return bool(self.errors) and all(error.rate_limited for error in self.errors)


@dataclass(frozen=True, slots=True)
class StreamText:
    text: str


@dataclass(frozen=True, slots=True)
class StreamDone:
    usage: Usage


StreamPiece = StreamText | StreamDone


class LLMProvider(Protocol):
    name: str

    async def structured(
        self, *, system: str, user: str, schema: type[M], purpose: Purpose
    ) -> tuple[M, Usage]: ...

    def stream(self, *, system: str, user: str, purpose: Purpose) -> AsyncIterator[StreamPiece]: ...
