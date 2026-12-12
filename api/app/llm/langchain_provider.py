"""Groq and Gemini through LangChain chat models, behind LLMProvider."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Mapping
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.extraction.types import Usage
from app.llm.base import LLMError, M, Purpose, StreamDone, StreamPiece, StreamText


def _is_rate_limit(exc: BaseException) -> bool:
    if "RateLimit" in type(exc).__name__:
        return True
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status == 429:
        return True
    text = str(exc)[:300]
    return "429" in text or "RESOURCE_EXHAUSTED" in text or "rate limit" in text.lower()


def _usage_from(message: Any, provider: str, model: str, started: float) -> Usage:
    meta = getattr(message, "usage_metadata", None) or {}
    return Usage(
        provider=provider,
        model=model,
        input_tokens=int(meta.get("input_tokens", 0)),
        output_tokens=int(meta.get("output_tokens", 0)),
        latency_ms=round((time.perf_counter() - started) * 1000),
    )


class LangChainProvider:
    def __init__(
        self,
        name: str,
        models: Mapping[Purpose, BaseChatModel],
        model_names: Mapping[Purpose, str],
        timeout_seconds: float,
    ) -> None:
        self.name = name
        self._models = dict(models)
        self._names = dict(model_names)
        self._timeout = timeout_seconds

    @staticmethod
    def _messages(system: str, user: str) -> list[BaseMessage]:
        return [SystemMessage(content=system), HumanMessage(content=user)]

    async def structured(
        self, *, system: str, user: str, schema: type[M], purpose: Purpose
    ) -> tuple[M, Usage]:
        model = self._models[purpose]
        runnable = model.with_structured_output(schema, include_raw=True)
        started = time.perf_counter()
        try:
            async with asyncio.timeout(self._timeout):
                result = await runnable.ainvoke(self._messages(system, user))
        except TimeoutError as exc:
            raise LLMError(self.name, "timed out") from exc
        except Exception as exc:  # provider SDKs raise many types; all mean "this provider failed"
            raise LLMError(self.name, type(exc).__name__, rate_limited=_is_rate_limit(exc)) from exc
        if not isinstance(result, dict):
            raise LLMError(self.name, "unexpected structured output shape")
        parsed = result.get("parsed")
        if not isinstance(parsed, schema):
            raise LLMError(
                self.name, f"output did not match the schema: {result.get('parsing_error')}"
            )
        return parsed, _usage_from(result.get("raw"), self.name, self._names[purpose], started)

    async def stream(
        self, *, system: str, user: str, purpose: Purpose
    ) -> AsyncIterator[StreamPiece]:
        model = self._models[purpose]
        started = time.perf_counter()
        input_tokens = output_tokens = 0
        try:
            async with asyncio.timeout(self._timeout * 2):
                async for chunk in model.astream(self._messages(system, user)):
                    meta = getattr(chunk, "usage_metadata", None) or {}
                    input_tokens += int(meta.get("input_tokens", 0))
                    output_tokens += int(meta.get("output_tokens", 0))
                    # Gemini 3 sends a list of content blocks, Groq a string; .text reads
                    # the text from either and leaves out reasoning blocks.
                    text = str(chunk.text)
                    if text:
                        yield StreamText(text)
        except TimeoutError as exc:
            raise LLMError(self.name, "timed out") from exc
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(self.name, type(exc).__name__, rate_limited=_is_rate_limit(exc)) from exc
        yield StreamDone(
            Usage(
                provider=self.name,
                model=self._names[purpose],
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=round((time.perf_counter() - started) * 1000),
            )
        )
