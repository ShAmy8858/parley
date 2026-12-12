"""The extractor the engine uses: the model when it is available, rules always."""

from __future__ import annotations

from dataclasses import replace

from app.domain.lead import Field
from app.extraction.llm import LLMExtractor
from app.extraction.rules import RuleExtractor
from app.extraction.types import Evidence, Extraction, Intent
from app.llm.base import LLMUnavailable

# Fields where the deterministic parse is more precise than the model's.
RULES_WIN: frozenset[Field] = frozenset({Field.PHONE})


def merge(model: Extraction, rules: Extraction) -> Extraction:
    by_field: dict[Field, Evidence] = {item.field: item for item in model.evidence}
    for item in rules.evidence:
        if item.field in RULES_WIN or item.field not in by_field:
            by_field[item.field] = item
    intent = model.intent
    if by_field and intent not in (Intent.REQUEST_HUMAN,):
        intent = Intent.PROVIDE_INFO
    elif not by_field and intent is Intent.OTHER:
        intent = rules.intent
    return replace(
        model,
        evidence=tuple(by_field.values()),
        intent=intent,
        # The model always names a language, even for "Islamabad". Trust it only when the
        # message shows one at all; otherwise the conversation keeps its language.
        language=model.language if rules.language is not None else None,
        question=model.question or rules.question,
        extractor=f"{model.extractor}+rules",
    )


class HybridExtractor:
    def __init__(self, rules: RuleExtractor, model: LLMExtractor | None) -> None:
        self._rules = rules
        self._model = model

    @property
    def has_model(self) -> bool:
        return self._model is not None

    async def extract(
        self, message: str, awaiting: Field | None, *, allow_model: bool
    ) -> Extraction:
        from_rules = self._rules.extract(message, awaiting)
        if self._model is None or not allow_model:
            return from_rules
        try:
            from_model = await self._model.extract(message, awaiting)
        except LLMUnavailable:
            return replace(from_rules, model_unavailable=True)
        return merge(from_model, from_rules)
