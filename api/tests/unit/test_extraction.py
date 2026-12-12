import pytest

from app.domain.lead import Field, PropertyType, RoofOwnership, Timeline
from app.extraction.amounts import find_amount
from app.extraction.hybrid import HybridExtractor
from app.extraction.llm import LLMExtraction, LLMExtractor, validate_extraction
from app.extraction.rules import RuleExtractor, detect_language
from app.extraction.types import Intent, Language
from app.llm.base import LLMError, LLMUnavailable
from tests.fakes import FakeLLM

rules = RuleExtractor()


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("bijli ka bill 45 hazar ata hai", 45_000),
        ("around 45k", 45_000),
        ("1.2 lakh", 120_000),
        ("Rs. 32,000", 32_000),
        ("32,000 rupay", 32_000),
        ("pachas hazar", 50_000),
        ("dedh lakh", 150_000),
        ("forty five thousand", 45_000),
        ("forty-five thousand", 45_000),
    ],
)
def test_amounts(text: str, amount: int) -> None:
    match = find_amount(text, allow_bare=False)
    assert match is not None and match.amount == amount


def test_amounts_skip_units_and_need_context_for_bare_numbers() -> None:
    assert find_amount("800 units", allow_bare=True) is None
    assert find_amount("45000", allow_bare=False) is None
    match = find_amount("45000", allow_bare=True)
    assert match is not None and match.amount == 45_000


def _values(text: str, awaiting: Field | None = None) -> dict[Field, object]:
    return rules.extract(text, awaiting).values()


def test_demo_opening_message() -> None:
    result = rules.extract("bijli ka bill 45 hazar ata hai, solar lagwana hai", Field.MONTHLY_BILL)
    assert result.values() == {Field.MONTHLY_BILL: 45_000}
    assert result.evidence[0].quote == "45 hazar"
    assert result.language is Language.ROMAN_UR
    assert result.intent is Intent.PROVIDE_INFO


@pytest.mark.parametrize(
    ("text", "awaiting", "expected"),
    [
        ("apni chhat hai", Field.ROOF, {Field.ROOF: RoofOwnership.OWN}),
        ("haan", Field.ROOF, {Field.ROOF: RoofOwnership.OWN}),
        ("nahi, kiraye par hai", Field.ROOF, {Field.ROOF: RoofOwnership.RENTED}),
        (
            "we live in an apartment",
            None,
            {Field.ROOF: RoofOwnership.SHARED, Field.PROPERTY: PropertyType.HOUSE},
        ),
        ("ghar ke liye", Field.PROPERTY, {Field.PROPERTY: PropertyType.HOUSE}),
        ("meri dukaan hai", Field.PROPERTY, {Field.PROPERTY: PropertyType.SHOP}),
        ("Islamabad", Field.CITY, {Field.CITY: "Islamabad"}),
        ("Fateh Jang", Field.CITY, {Field.CITY: "Fateh Jang"}),
        ("is mahine", Field.TIMELINE, {Field.TIMELINE: Timeline.WITHIN_1_MONTH}),
        ("agle mahine", Field.TIMELINE, {Field.TIMELINE: Timeline.MONTHS_1_3}),
        ("2-3 months", Field.TIMELINE, {Field.TIMELINE: Timeline.MONTHS_1_3}),
        ("abhi nahi, agle saal", Field.TIMELINE, {Field.TIMELINE: Timeline.LATER}),
        ("jaldi", Field.TIMELINE, {Field.TIMELINE: Timeline.WITHIN_1_MONTH}),
        ("mera naam Ayesha Khan hai", Field.NAME, {Field.NAME: "Ayesha Khan"}),
        ("Bilal", Field.NAME, {Field.NAME: "Bilal"}),
        ("0300-1234567", Field.PHONE, {Field.PHONE: "+923001234567"}),
    ],
)
def test_rule_extractor_fields(
    text: str, awaiting: Field | None, expected: dict[Field, object]
) -> None:
    assert _values(text, awaiting) == expected


def test_this_months_bill_is_not_a_timeline() -> None:
    assert _values("is mahine ka bill 60k aaya", Field.MONTHLY_BILL) == {Field.MONTHLY_BILL: 60_000}


def test_a_phone_number_is_not_a_bill() -> None:
    assert _values("0300 1234567", Field.MONTHLY_BILL) == {Field.PHONE: "+923001234567"}


def test_i_am_interested_is_not_a_name() -> None:
    assert Field.NAME not in _values("I am interested in solar")


def test_weak_timeline_words_need_the_question() -> None:
    assert Field.TIMELINE not in _values("jaldi batao", Field.CITY)


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("yes", Intent.AFFIRM),
        ("ji theek hai", Intent.AFFIRM),
        ("nahi galat hai", Intent.DENY),
        ("I want to talk to a real person", Intent.REQUEST_HUMAN),
        ("kisi insaan se baat karwao", Intent.REQUEST_HUMAN),
        ("do you do net metering?", Intent.ASK_QUESTION),
        ("Assalam o alaikum", Intent.GREETING),
        ("asdfgh", Intent.OTHER),
    ],
)
def test_intents(text: str, intent: Intent) -> None:
    assert rules.extract(text, None).intent is intent


def test_language_detection() -> None:
    assert detect_language("What is the cost for a 10 kW system") is Language.EN
    assert detect_language("kitna kharcha aayega") is Language.ROMAN_UR
    assert detect_language("0300 1234567") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Islamabad", None),
        ("Usman Tariq", None),
        ("ok", None),
        ("haan", Language.ROMAN_UR),
        ("foran chahiye", Language.ROMAN_UR),
        ("ghar to apna hai", Language.ROMAN_UR),
        ("is mahine", Language.ROMAN_UR),
        ("yes", Language.EN),
        ("in 3 to 6 months", Language.EN),
        ("My shop's bill is about 60k a month", Language.EN),
        ("mera naam Ayesha Khan hai", Language.ROMAN_UR),
    ],
)
def test_language_needs_a_signal(text: str, expected: Language | None) -> None:
    assert detect_language(text) is expected
    assert detect_language("بجلی کا بل") is Language.ROMAN_UR


def test_validate_extraction_drops_quotes_not_in_the_message() -> None:
    raw = LLMExtraction(
        monthly_bill_pkr=45_000,
        monthly_bill_pkr_quote="45 hazar",
        city="Islamabad",
        city_quote="Islamabad",  # invented: not in the message
        intent="provide_info",
    )
    kept = validate_extraction(raw, "bill 45 hazar hai")
    assert [(item.field, item.value) for item in kept] == [(Field.MONTHLY_BILL, 45_000)]


def test_validate_extraction_checks_values() -> None:
    message = "bill 3 hazar, I am Zara, number 0300 1234567"
    raw = LLMExtraction(
        monthly_bill_pkr=3,  # below the minimum bill
        monthly_bill_pkr_quote="3 hazar",
        name="Zara Ahmed",  # more than the quote says
        name_quote="Zara",
        phone="garbage",
        phone_quote="0300 1234567",
    )
    kept = {item.field: item.value for item in validate_extraction(raw, message)}
    assert kept == {Field.PHONE: "+923001234567"}


async def test_hybrid_prefers_the_rules_phone_and_fills_gaps() -> None:
    message = "Mera naam Sana hai, 0333 9876543, bill 30k"
    model_result = LLMExtraction(
        name="Sana",
        name_quote="Sana",
        phone="+92333987654",
        phone_quote="0333 987654",
        intent="provide_info",
    )
    extractor = HybridExtractor(rules, LLMExtractor(FakeLLM(structured=[model_result])))
    result = await extractor.extract(message, None, allow_model=True)
    values = result.values()
    assert values[Field.PHONE] == "+923339876543"
    assert values[Field.NAME] == "Sana"
    assert values[Field.MONTHLY_BILL] == 30_000
    assert result.extractor == "fake:fake-1+rules"


async def test_hybrid_falls_back_to_rules_when_the_model_is_down() -> None:
    down = LLMUnavailable([LLMError("groq", "429", rate_limited=True)])
    extractor = HybridExtractor(rules, LLMExtractor(FakeLLM(structured=[down])))
    result = await extractor.extract("45k", Field.MONTHLY_BILL, allow_model=True)
    assert result.values() == {Field.MONTHLY_BILL: 45_000}
    assert result.model_unavailable
    assert result.extractor == "rules"


async def test_hybrid_skips_the_model_when_not_allowed() -> None:
    llm = FakeLLM()
    extractor = HybridExtractor(rules, LLMExtractor(llm))
    await extractor.extract("45k", Field.MONTHLY_BILL, allow_model=False)
    assert llm.prompts == []


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("derh lakh", 150_000),
        ("sawa lakh", 125_000),
        ("sawa do lakh", 225_000),
        ("sarhe teen lakh", 350_000),
        ("paune do lakh", 175_000),
        ("dhai lakh", 250_000),
    ],
)
def test_fraction_words(text: str, amount: int) -> None:
    match = find_amount(f"bill {text} aata hai", allow_bare=False)
    assert match is not None and match.amount == amount


def test_mine_needs_the_roof_in_view() -> None:
    assert RuleExtractor().extract("the roof is mine", None).values() == {
        Field.ROOF: RoofOwnership.OWN
    }
    assert Field.ROOF not in RuleExtractor().extract("that idea is mine", None).values()
