"""Lead scoring: a pure function from lead fields to a score from 0 to 100 and a tier.

The rules are data so the owner can read and change them, and so the demo page can
print the same table this function uses. The same lead always gets the same score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.domain.lead import LeadFields, RoofOwnership, Timeline


class Tier(StrEnum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


HOT_FROM = 70
WARM_FROM = 40

# (minimum bill in PKR, points, label). Checked from the top; the first match wins.
BILL_BANDS: tuple[tuple[int, int, str], ...] = (
    (40_000, 35, "Bill PKR 40,000 or more"),
    (25_000, 27, "Bill PKR 25,000 to 39,999"),
    (15_000, 18, "Bill PKR 15,000 to 24,999"),
    (8_000, 9, "Bill PKR 8,000 to 14,999"),
    (0, 2, "Bill under PKR 8,000"),
)
ROOF_POINTS: dict[RoofOwnership, tuple[int, str]] = {
    RoofOwnership.OWN: (20, "Owns the roof"),
    RoofOwnership.SHARED: (8, "Shared roof"),
    RoofOwnership.RENTED: (4, "Rented building"),
}
TIMELINE_POINTS: dict[Timeline, tuple[int, str]] = {
    Timeline.WITHIN_1_MONTH: (25, "Wants it within a month"),
    Timeline.MONTHS_1_3: (18, "Wants it in 1 to 3 months"),
    Timeline.MONTHS_3_6: (9, "Wants it in 3 to 6 months"),
    Timeline.LATER: (3, "Later, or exploring"),
}
IN_AREA_POINTS = 10
PHONE_POINTS = 10

MAX_SCORE = BILL_BANDS[0][1] + 20 + 25 + IN_AREA_POINTS + PHONE_POINTS


@dataclass(frozen=True, slots=True)
class ScoreLine:
    rule: str
    points: int
    max_points: int


@dataclass(frozen=True, slots=True)
class ScoreResult:
    score: int
    tier: Tier
    lines: tuple[ScoreLine, ...]
    caps: tuple[str, ...] = field(default=())


def _tier_for(score: int) -> Tier:
    if score >= HOT_FROM:
        return Tier.HOT
    if score >= WARM_FROM:
        return Tier.WARM
    return Tier.COLD


def score_lead(fields: LeadFields, in_service_area: bool | None) -> ScoreResult:
    lines: list[ScoreLine] = []

    if fields.monthly_bill_pkr is not None:
        for minimum, points, label in BILL_BANDS:
            if fields.monthly_bill_pkr >= minimum:
                lines.append(ScoreLine(label, points, BILL_BANDS[0][1]))
                break
    else:
        lines.append(ScoreLine("Bill unknown", 0, BILL_BANDS[0][1]))

    if fields.roof_ownership is not None:
        points, label = ROOF_POINTS[fields.roof_ownership]
        lines.append(ScoreLine(label, points, 20))
    else:
        lines.append(ScoreLine("Roof unknown", 0, 20))

    if fields.timeline is not None:
        points, label = TIMELINE_POINTS[fields.timeline]
        lines.append(ScoreLine(label, points, 25))
    else:
        lines.append(ScoreLine("Timeline unknown", 0, 25))

    if in_service_area is True:
        lines.append(ScoreLine("In the service area", IN_AREA_POINTS, IN_AREA_POINTS))
    elif in_service_area is False:
        lines.append(ScoreLine("Outside the service area", 0, IN_AREA_POINTS))
    else:
        lines.append(ScoreLine("Service area unknown", 0, IN_AREA_POINTS))

    if fields.phone is not None:
        lines.append(ScoreLine("Gave a phone number", PHONE_POINTS, PHONE_POINTS))
    else:
        lines.append(ScoreLine("No phone number", 0, PHONE_POINTS))

    score = sum(line.points for line in lines)
    tier = _tier_for(score)
    caps: list[str] = []

    # Caps express what a salesperson can act on, whatever the points say.
    if in_service_area is False and tier is not Tier.COLD:
        tier = Tier.COLD
        caps.append("Outside the service area: capped at cold")
    if fields.phone is None and tier is Tier.HOT:
        tier = Tier.WARM
        caps.append("No phone number: capped at warm")

    return ScoreResult(score=score, tier=tier, lines=tuple(lines), caps=tuple(caps))


def rules_table() -> dict[str, object]:
    """The rules as plain data, exported for the demo page."""
    return {
        "max_score": MAX_SCORE,
        "tiers": {"hot_from": HOT_FROM, "warm_from": WARM_FROM},
        "groups": [
            {
                "name": "Monthly bill",
                "rules": [{"rule": label, "points": points} for _, points, label in BILL_BANDS],
            },
            {
                "name": "Roof",
                "rules": [
                    {"rule": label, "points": points} for points, label in ROOF_POINTS.values()
                ],
            },
            {
                "name": "Timeline",
                "rules": [
                    {"rule": label, "points": points} for points, label in TIMELINE_POINTS.values()
                ],
            },
            {
                "name": "Reachability",
                "rules": [
                    {"rule": "In the service area", "points": IN_AREA_POINTS},
                    {"rule": "Gave a phone number", "points": PHONE_POINTS},
                ],
            },
        ],
        "caps": [
            "Outside the service area: capped at cold",
            "No phone number: capped at warm",
        ],
    }
