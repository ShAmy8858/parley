"""Builds the provider chain from settings: Groq first, Gemini as the fallback."""

from __future__ import annotations

from app.core.config import Settings
from app.llm.base import LLMProvider
from app.llm.fallback import FallbackLLM

# The Gemini API refuses a client deadline under 10 s. LangChainProvider's own timeout
# (llm_timeout_seconds) still bounds every call.
GEMINI_MIN_DEADLINE_SECONDS = 10.0


def groq_reasoning_effort(model: str) -> str | None:
    """gpt-oss models reason before they answer. Low effort keeps that inside the token cap
    and the timeout; other Groq models reject the parameter, so they get none."""
    return "low" if model.startswith("openai/gpt-oss") else None


def build_llm(settings: Settings) -> FallbackLLM | None:
    providers: list[LLMProvider] = []
    timeout = settings.llm_timeout_seconds
    max_tokens = settings.llm_max_output_tokens

    if settings.groq_api_key:
        from langchain_groq import ChatGroq

        from app.llm.langchain_provider import LangChainProvider

        def groq(model: str) -> ChatGroq:
            return ChatGroq(
                model=model,
                api_key=settings.groq_api_key,
                temperature=0,
                max_tokens=max_tokens,
                timeout=timeout,
                max_retries=0,
                reasoning_effort=groq_reasoning_effort(model),
            )

        providers.append(
            LangChainProvider(
                "groq",
                models={
                    "extract": groq(settings.groq_extract_model),
                    "reply": groq(settings.groq_reply_model),
                },
                model_names={
                    "extract": settings.groq_extract_model,
                    "reply": settings.groq_reply_model,
                },
                timeout_seconds=timeout,
            )
        )

    if settings.gemini_api_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        from app.llm.langchain_provider import LangChainProvider

        gemini = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            api_key=settings.gemini_api_key,
            temperature=0,
            max_tokens=max_tokens,
            timeout=max(timeout, GEMINI_MIN_DEADLINE_SECONDS),
            max_retries=0,
        )
        providers.append(
            LangChainProvider(
                "gemini",
                models={"extract": gemini, "reply": gemini},
                model_names={"extract": settings.gemini_model, "reply": settings.gemini_model},
                timeout_seconds=timeout,
            )
        )

    return FallbackLLM(providers) if providers else None
