"""Test doubles for the language model and Telegram."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.extraction.types import Usage
from app.llm.base import LLMError, LLMUnavailable, M, Purpose, StreamDone, StreamPiece, StreamText


class FakeLLM:
    """Returns scripted results in order. An exception in the script is raised instead."""

    name = "fake"

    def __init__(
        self,
        structured: list[BaseModel | Exception] | None = None,
        streams: list[list[str] | Exception] | None = None,
    ) -> None:
        self.structured_script = list(structured or [])
        self.stream_script = list(streams or [])
        self.prompts: list[str] = []

    async def structured(
        self, *, system: str, user: str, schema: type[M], purpose: Purpose
    ) -> tuple[M, Usage]:
        self.prompts.append(user)
        if not self.structured_script:
            raise LLMUnavailable([LLMError("fake", "script exhausted")])
        item = self.structured_script.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, schema)
        return item, Usage(provider="fake", model="fake-1", input_tokens=10, output_tokens=5)

    async def stream(
        self, *, system: str, user: str, purpose: Purpose
    ) -> AsyncIterator[StreamPiece]:
        self.prompts.append(user)
        if not self.stream_script:
            raise LLMUnavailable([LLMError("fake", "script exhausted")])
        item = self.stream_script.pop(0)
        if isinstance(item, Exception):
            raise item
        for text in item:
            yield StreamText(text)
        yield StreamDone(Usage(provider="fake", model="fake-1", output_tokens=len(item)))


@dataclass
class FakeTelegram:
    sent: list[tuple[str, str, bool]] = field(default_factory=list)

    async def send_message(self, chat_id: str, text: str, *, ask_phone: bool = False) -> None:
        self.sent.append((chat_id, text, ask_phone))

    async def typing(self, chat_id: str) -> None:
        return None

    async def set_webhook(self, url: str, secret: str) -> None:
        return None
