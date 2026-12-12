"""Facts the web page shows that are owned by the API's code, exported as JSON so the page
never restates a rule by hand. A unit test fails when an exported copy is out of date."""

from __future__ import annotations

from app.dialogue.replies import GREETING
from app.dialogue.views import LABELS
from app.domain.lead import COLLECTION_ORDER
from app.scoring.rules import rules_table
from app.tools.estimate import (
    COST_PKR_PER_KW,
    MAX_SYSTEM_KW,
    MIN_SYSTEM_KW,
    SAVING_RATIO,
    TARIFF_PKR_PER_KWH,
    YIELD_KWH_PER_KW_PER_DAY,
)
from app.tools.service_area import service_area_names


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


def web_content() -> dict[str, dict[str, object]]:
    """File name under web/src/content -> its data."""
    return {"scoring-rules.json": rules_table(), "agent.json": agent_content()}
