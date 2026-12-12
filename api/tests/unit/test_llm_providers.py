"""The provider chain's settings and the streaming reader, without calling any model."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import Any

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from pydantic import SecretStr

from app.core.config import Settings
from app.llm.base import StreamDone, StreamText
from app.llm.factory import GEMINI_MIN_DEADLINE_SECONDS, build_llm, groq_reasoning_effort
from app.llm.langchain_provider import LangChainProvider


class ChunkedChat(BaseChatModel):
    """Streams the given chunks' content as they are: strings or lists of blocks."""

    chunks: list[Any]

    @property
    def _llm_type(self) -> str:
        return "chunked-test"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=""))])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        for content in self.chunks:
            yield ChatGenerationChunk(message=AIMessageChunk(content=content))

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        for content in self.chunks:
            yield ChatGenerationChunk(message=AIMessageChunk(content=content))


async def streamed_text(chunks: list[Any]) -> str:
    chat = ChunkedChat(chunks=chunks)
    provider = LangChainProvider(
        "test", {"extract": chat, "reply": chat}, {"extract": "m", "reply": "m"}, 5.0
    )
    parts: list[str] = []
    done = 0
    async for piece in provider.stream(system="s", user="u", purpose="reply"):
        if isinstance(piece, StreamText):
            parts.append(piece.text)
        elif isinstance(piece, StreamDone):  # pyright: ignore[reportUnnecessaryIsInstance]
            done += 1
    assert done == 1
    return "".join(parts)


async def test_stream_reads_plain_string_chunks() -> None:
    assert await streamed_text(["Theek hai,", " chhat apni hai?"]) == "Theek hai, chhat apni hai?"


async def test_stream_reads_text_blocks_and_skips_the_rest() -> None:
    # How Gemini 3 streams: lists of blocks, a trailing block with a signature and no text,
    # and nothing from a reasoning block.
    chunks: list[Any] = [
        [{"type": "reasoning", "reasoning": "the visitor gave a bill"}],
        [{"type": "text", "text": "Theek hai,", "index": 0}],
        [{"type": "text", "text": " chhat apni hai?", "index": 0}],
        [{"type": "text", "text": "", "extras": {"signature": "abc"}}],
        [],
    ]
    assert await streamed_text(chunks) == "Theek hai, chhat apni hai?"


def test_only_gpt_oss_models_get_a_reasoning_effort() -> None:
    assert groq_reasoning_effort("openai/gpt-oss-120b") == "low"
    assert groq_reasoning_effort("openai/gpt-oss-20b") == "low"
    assert groq_reasoning_effort("qwen/qwen3.8-27b") is None


def test_built_chain_sets_reasoning_and_the_gemini_deadline(settings: Settings) -> None:
    configured = settings.model_copy(
        update={
            "groq_api_key": SecretStr("gsk_test"),
            "gemini_api_key": SecretStr("gemini-test"),
            "llm_timeout_seconds": 8.0,
        }
    )
    llm = build_llm(configured)
    assert llm is not None
    assert llm.name == "groq+gemini"

    groq, gemini = llm._providers  # pyright: ignore[reportPrivateUsage]
    assert isinstance(groq, LangChainProvider)
    assert isinstance(gemini, LangChainProvider)
    extract = groq._models["extract"]  # pyright: ignore[reportPrivateUsage]
    reply = groq._models["reply"]  # pyright: ignore[reportPrivateUsage]
    assert isinstance(extract, ChatGroq)
    assert isinstance(reply, ChatGroq)
    assert extract.model_name == configured.groq_extract_model
    assert extract.reasoning_effort == "low"
    assert reply.reasoning_effort == "low"

    chat = gemini._models["reply"]  # pyright: ignore[reportPrivateUsage]
    assert isinstance(chat, ChatGoogleGenerativeAI)
    assert chat.timeout == GEMINI_MIN_DEADLINE_SECONDS
    # The provider's own limit stays the configured one.
    assert gemini._timeout == 8.0  # pyright: ignore[reportPrivateUsage]
