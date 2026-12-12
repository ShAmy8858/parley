from dataclasses import replace
from typing import Any

import pytest

from app.dialogue.plan import HandoffReason, Note, ReplyKind, ReplyPlan
from app.dialogue.replies import GREETING, QUESTIONS, estimate_sentence, render
from app.dialogue.writer import Chunk, Final, Replace, ReplyWriter, check_reply
from app.domain.lead import Field, LeadFields, PropertyType, RoofOwnership, Timeline
from app.extraction.types import Language
from app.llm.base import LLMError, LLMUnavailable
from app.scoring.rules import Tier
from app.tools.estimate import estimate_system
from tests.fakes import FakeLLM

COMPLETE = LeadFields(
    monthly_bill_pkr=45_000,
    roof_ownership=RoofOwnership.OWN,
    property_type=PropertyType.HOUSE,
    city="Islamabad",
    timeline=Timeline.WITHIN_1_MONTH,
    name="Ayesha Khan",
    phone="+923001234567",
)


def plan(kind: ReplyKind, language: Language = Language.EN, **changes: Any) -> ReplyPlan:
    return replace(ReplyPlan(kind=kind, language=language, fields=COMPLETE), **changes)


@pytest.mark.parametrize("language", list(Language))
@pytest.mark.parametrize("kind", list(ReplyKind))
def test_every_reply_renders_plainly(kind: ReplyKind, language: Language) -> None:
    text = render(
        plan(
            kind,
            language,
            ask=Field.ROOF,
            reason=HandoffReason.REQUESTED,
            tier=Tier.WARM,
            estimate=estimate_system(45_000, PropertyType.HOUSE),
        )
    )
    assert text
    assert "!" not in text
    assert "happy to help" not in text.lower()
    assert "  " not in text


def test_ask_acknowledges_the_bill_with_the_number() -> None:
    text = render(plan(ReplyKind.ASK, ask=Field.ROOF, acknowledged=(Field.MONTHLY_BILL,)))
    assert text == f"PKR 45,000 a month, got it. {QUESTIONS[Language.EN][Field.ROOF]}"


def test_roman_urdu_ask() -> None:
    text = render(
        plan(ReplyKind.ASK, Language.ROMAN_UR, ask=Field.ROOF, acknowledged=(Field.MONTHLY_BILL,))
    )
    assert text == "45,000 rupay mahana, theek hai. Chhat aap ki apni hai ya ghar kiraye par hai?"


def test_estimate_reply_carries_the_tool_numbers() -> None:
    estimate = estimate_system(45_000, PropertyType.HOUSE)
    text = render(
        plan(ReplyKind.ESTIMATE, ask=Field.TIMELINE, estimate=estimate, acknowledged=(Field.CITY,))
    )
    assert "7 kW" in text and "PKR 980,000" in text and "2.3 years" in text
    assert text.endswith("?")


def test_confirm_reads_back_the_record() -> None:
    text = render(plan(ReplyKind.CONFIRM))
    assert text == (
        "Here is what I have: Ayesha Khan, 0300 1234567. A house in Islamabad, own roof, "
        "bill PKR 45,000 a month, installing within a month. Is that right?"
    )


def test_hot_handoff_names_the_phone() -> None:
    text = render(plan(ReplyKind.HANDOFF, reason=HandoffReason.HOT_LEAD))
    assert text == (
        "Thanks, Ayesha. Your details are with our sales team, and someone will call you "
        "on 0300 1234567 today."
    )


def test_out_of_area_done_says_so() -> None:
    fields = replace(COMPLETE, city="Lahore")
    text = render(plan(ReplyKind.DONE, fields=fields, tier=Tier.COLD, notes=(Note.OUT_OF_AREA,)))
    assert "don't install in Lahore" in text


def test_greeting_asks_for_the_bill() -> None:
    assert GREETING.endswith(QUESTIONS[Language.EN][Field.MONTHLY_BILL])


DRAFT = "PKR 45,000 a month, got it. Do you own the roof, or is the building rented?"


def test_check_reply_accepts_a_faithful_rewrite() -> None:
    assert (
        check_reply("Thanks, PKR 45,000 noted. Do you own the roof, or rent?", DRAFT, "45k") is None
    )


@pytest.mark.parametrize(
    ("candidate", "reason"),
    [
        ("A 12 kW system would suit you. Do you own the roof?", "numbers not in the draft"),
        ("PKR 45,000 noted, thanks.", "dropped the question"),
        ("See https://example.com. Do you own the roof?", "banned content"),
        ("I'd be happy to help. Do you own the roof?", "banned content"),
        ("", "empty"),
        ("x" * 500 + "?", "too long"),
    ],
)
def test_check_reply_rejects(candidate: str, reason: str) -> None:
    result = check_reply(candidate, DRAFT, "45k")
    assert result is not None and result.startswith(reason)


def test_numbers_the_visitor_said_are_allowed() -> None:
    assert (
        check_reply("A 10 kW system is possible. Do you own the roof?", DRAFT, "is 10 kW enough?")
        is None
    )


async def _collect(writer: ReplyWriter, reply_plan: ReplyPlan) -> list[object]:
    return [piece async for piece in writer.write(reply_plan, "45k", allow_model=True)]


async def test_writer_streams_a_valid_model_reply() -> None:
    writer = ReplyWriter(FakeLLM(streams=[["PKR 45,000 noted. ", "Do you own the roof?"]]))
    pieces = await _collect(
        writer, plan(ReplyKind.ASK, ask=Field.ROOF, acknowledged=(Field.MONTHLY_BILL,))
    )
    assert pieces[:2] == [Chunk("PKR 45,000 noted. "), Chunk("Do you own the roof?")]
    final = pieces[-1]
    assert isinstance(final, Final) and final.writer == "fake:fake-1"
    assert final.text == "PKR 45,000 noted. Do you own the roof?"


async def test_writer_replaces_an_invented_number_with_the_template() -> None:
    writer = ReplyWriter(FakeLLM(streams=[["You need 15 kW. Do you own the roof?"]]))
    reply_plan = plan(ReplyKind.ASK, ask=Field.ROOF, acknowledged=(Field.MONTHLY_BILL,))
    pieces = await _collect(writer, reply_plan)
    assert isinstance(pieces[1], Replace) and pieces[1].text == render(reply_plan)
    final = pieces[-1]
    assert isinstance(final, Final)
    assert final.writer == "template" and final.rejected_reason is not None


async def test_writer_uses_the_template_when_the_model_is_down() -> None:
    down = LLMUnavailable([LLMError("groq", "timed out")])
    writer = ReplyWriter(FakeLLM(streams=[down]))
    reply_plan = plan(ReplyKind.ASK, ask=Field.ROOF)
    pieces = await _collect(writer, reply_plan)
    assert pieces[0] == Chunk(render(reply_plan))
    assert isinstance(pieces[-1], Final) and pieces[-1].model_unavailable


async def test_writer_turns_exclamation_marks_into_full_stops() -> None:
    writer = ReplyWriter(FakeLLM(streams=[["Great! Do you own the roof?"]]))
    pieces = await _collect(writer, plan(ReplyKind.ASK, ask=Field.ROOF))
    final = pieces[-1]
    assert isinstance(final, Final) and final.text == "Great. Do you own the roof?"


@pytest.mark.parametrize(
    ("bill", "article"),
    [(45_000, "A 7 kW"), (52_000, "An 8 kW"), (70_000, "An 11 kW"), (60_000, "A 10 kW")],
)
def test_english_estimate_uses_the_right_article(bill: int, article: str) -> None:
    estimate = estimate_system(bill, PropertyType.HOUSE)
    assert estimate_sentence(Language.EN, estimate).startswith(article)
