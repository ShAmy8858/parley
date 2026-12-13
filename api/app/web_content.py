"""Facts the web page shows that are owned by the API's code, exported as JSON so the page
never restates a rule by hand. A unit test fails when an exported copy is out of date."""

from __future__ import annotations

import json
from enum import Enum
from pathlib import Path

from app.dialogue.replies import GREETING
from app.dialogue.views import LABELS, display_value
from app.domain.lead import (
    COLLECTION_ORDER,
    Field,
    LeadFields,
    PropertyType,
    RoofOwnership,
    Timeline,
)
from app.extraction.rules import RuleExtractor
from app.scoring.rules import rules_table, score_lead
from app.tools.estimate import (
    COST_PKR_PER_KW,
    MAX_SYSTEM_KW,
    MIN_SYSTEM_KW,
    SAVING_RATIO,
    TARIFF_PKR_PER_KWH,
    YIELD_KWH_PER_KW_PER_DAY,
    estimate_system,
)
from app.tools.service_area import service_area_names

EVAL_SET = Path(__file__).parents[1] / "evals" / "roman_urdu.jsonl"

# Test-set messages the home page runs in its marquee, by case id.
MARQUEE_CASES = (
    "bill-hazar",
    "bill-derh-lakh",
    "roof-makan-apna",
    "city-isloo",
    "property-factory-city",
    "bill-not-timeline",
    "timeline-foran",
    "mixed-english",
    "city-pindi",
    "name-bol-raha",
    "bill-sawa-lakh",
    "phone-whatsapp",
    "roof-kiraye",
)

# Three visitors for the drawing in the home page's hero: each message, and the field the
# agent had just asked for when it arrived.
HERO_VISITORS: tuple[tuple[tuple[str, Field | None], ...], ...] = (
    (
        ("bijli ka bill 45 hazar ata hai, solar lagwana hai", Field.MONTHLY_BILL),
        ("apni chhat hai", Field.ROOF),
        ("ghar ke liye", Field.PROPERTY),
        ("Islamabad", Field.CITY),
        ("is mahine", Field.TIMELINE),
        ("mera naam Ayesha Khan hai", Field.NAME),
        ("0300 1234567", Field.PHONE),
    ),
    (
        ("dukaan kiraye ki hai Gujar Khan mein, bill 60k", Field.MONTHLY_BILL),
        ("do teen mahine tak", Field.TIMELINE),
        ("main Usman bol raha hoon", Field.NAME),
        ("mera number 0321 7654321 hai", Field.PHONE),
    ),
    (
        ("Rawalpindi mein apna ghar hai, bill 30 hazar", Field.MONTHLY_BILL),
        ("chhe mahine mein", Field.TIMELINE),
        ("Bilal", Field.NAME),
        ("03111234567 pe whatsapp kar dein", Field.PHONE),
    ),
)

# The PRD's demo lead, as the "how it works" scene shows it once confirmed.
DEMO_LEAD = LeadFields(
    monthly_bill_pkr=45_000,
    roof_ownership=RoofOwnership.OWN,
    property_type=PropertyType.HOUSE,
    city="Islamabad",
    timeline=Timeline.WITHIN_1_MONTH,
    name="Ayesha Khan",
    phone="+923001234567",
)


def agent_content() -> dict[str, object]:
    return {
        "greeting": GREETING,
        "fields": [{"name": field.value, "label": LABELS[field]} for field in COLLECTION_ORDER],
        "service_area": service_area_names(),
        "estimate": {
            "tariff_pkr_per_kwh": {kind.value: price for kind, price in TARIFF_PKR_PER_KWH.items()},
            "yield_kwh_per_kw_per_day": YIELD_KWH_PER_KW_PER_DAY,
            "cost_pkr_per_kw": COST_PKR_PER_KW,
            "saving_ratio": SAVING_RATIO,
            "min_system_kw": MIN_SYSTEM_KW,
            "max_system_kw": MAX_SYSTEM_KW,
        },
    }


def _read(message: str, awaiting: Field | None) -> dict[str, object]:
    """A message as the rule-based reader takes it apart: each field, its quote and its display."""
    extraction = RuleExtractor().extract(message, awaiting)
    evidence = sorted(extraction.evidence, key=lambda item: item.start)
    spans: list[dict[str, object]] = []
    for item in evidence:
        value = item.value.value if isinstance(item.value, Enum) else item.value
        assert isinstance(value, str | int)
        spans.append(
            {
                "field": item.field.value,
                "quote": item.quote,
                "start": item.start,
                "end": item.end,
                "display": display_value(item.field, value),
            }
        )
    return {"text": message, "spans": spans}


def showcase_content() -> dict[str, object]:
    """What the home page shows outside the live console, read by the same code the agent uses."""
    cases: dict[str, dict[str, str | None]] = {}
    for line in EVAL_SET.read_text(encoding="utf-8").splitlines():
        if line.strip():
            raw = json.loads(line)
            cases[raw["id"]] = {"message": raw["message"], "awaiting": raw.get("awaiting")}
    marquee: list[dict[str, object]] = []
    for case_id in MARQUEE_CASES:
        case = cases[case_id]
        message, awaiting = case["message"], case["awaiting"]
        assert message is not None
        marquee.append(_read(message, Field(awaiting) if awaiting else None))

    bill = DEMO_LEAD.monthly_bill_pkr
    assert bill is not None and DEMO_LEAD.property_type is not None
    estimate = estimate_system(bill, DEMO_LEAD.property_type)
    score = score_lead(DEMO_LEAD, in_service_area=True)
    return {
        "marquee": marquee,
        "hero": [
            [_read(message, awaiting) for message, awaiting in visitor] for visitor in HERO_VISITORS
        ],
        "demo": {
            "estimate": {
                "system_kw": estimate.system_kw,
                "cost_pkr": estimate.cost_pkr,
                "monthly_saving_pkr": estimate.monthly_saving_pkr,
                "payback_years": estimate.payback_years,
            },
            "score": {
                "score": score.score,
                "tier": score.tier.value,
                "lines": [
                    {"rule": line.rule, "points": line.points, "max_points": line.max_points}
                    for line in score.lines
                ],
            },
        },
    }


def web_content() -> dict[str, dict[str, object]]:
    """File name under web/src/content -> its data."""
    return {
        "scoring-rules.json": rules_table(),
        "agent.json": agent_content(),
        "showcase.json": showcase_content(),
    }
