import pytest

from app.domain.lead import LeadFields, RoofOwnership, Timeline
from app.scoring.rules import MAX_SCORE, Tier, score_lead

HOT_LEAD = LeadFields(
    monthly_bill_pkr=45_000,
    roof_ownership=RoofOwnership.OWN,
    timeline=Timeline.WITHIN_1_MONTH,
    phone="+923001234567",
)


def test_max_score_is_100() -> None:
    assert MAX_SCORE == 100


def test_demo_lead_scores_100_and_hot() -> None:
    result = score_lead(HOT_LEAD, in_service_area=True)
    assert result.score == 100
    assert result.tier is Tier.HOT
    assert result.caps == ()
    assert [line.points for line in result.lines] == [35, 20, 25, 10, 10]


@pytest.mark.parametrize(
    ("bill", "points"),
    [
        (500, 2),
        (7_999, 2),
        (8_000, 9),
        (14_999, 9),
        (15_000, 18),
        (24_999, 18),
        (25_000, 27),
        (39_999, 27),
        (40_000, 35),
        (5_000_000, 35),
    ],
)
def test_bill_band_edges(bill: int, points: int) -> None:
    result = score_lead(LeadFields(monthly_bill_pkr=bill), in_service_area=None)
    assert result.lines[0].points == points


@pytest.mark.parametrize(
    ("roof", "points"),
    [(RoofOwnership.OWN, 20), (RoofOwnership.SHARED, 8), (RoofOwnership.RENTED, 4)],
)
def test_roof_points(roof: RoofOwnership, points: int) -> None:
    assert score_lead(LeadFields(roof_ownership=roof), None).lines[1].points == points


@pytest.mark.parametrize(
    ("timeline", "points"),
    [
        (Timeline.WITHIN_1_MONTH, 25),
        (Timeline.MONTHS_1_3, 18),
        (Timeline.MONTHS_3_6, 9),
        (Timeline.LATER, 3),
    ],
)
def test_timeline_points(timeline: Timeline, points: int) -> None:
    assert score_lead(LeadFields(timeline=timeline), None).lines[2].points == points


def test_empty_lead_scores_zero_and_cold() -> None:
    result = score_lead(LeadFields(), in_service_area=None)
    assert result.score == 0
    assert result.tier is Tier.COLD


def test_tier_thresholds() -> None:
    # 35 + 20 + 9 + 0 + 10 = 74 -> hot; drop the phone -> 64 -> warm
    lead = LeadFields(
        monthly_bill_pkr=45_000,
        roof_ownership=RoofOwnership.OWN,
        timeline=Timeline.MONTHS_3_6,
        phone="+923001234567",
    )
    assert score_lead(lead, None).score == 74
    assert score_lead(lead, None).tier is Tier.HOT
    # 18 + 4 + 18 + 0 + 0 = 40 -> warm, the lowest warm score
    warm_edge = LeadFields(
        monthly_bill_pkr=15_000, roof_ownership=RoofOwnership.RENTED, timeline=Timeline.MONTHS_1_3
    )
    assert score_lead(warm_edge, None).score == 40
    assert score_lead(warm_edge, None).tier is Tier.WARM


def test_outside_service_area_is_capped_at_cold() -> None:
    result = score_lead(HOT_LEAD, in_service_area=False)
    assert result.score == 90
    assert result.tier is Tier.COLD
    assert result.caps == ("Outside the service area: capped at cold",)


def test_no_phone_cannot_be_hot() -> None:
    lead = LeadFields(
        monthly_bill_pkr=45_000, roof_ownership=RoofOwnership.OWN, timeline=Timeline.WITHIN_1_MONTH
    )
    result = score_lead(lead, in_service_area=True)
    assert result.score == 90
    assert result.tier is Tier.WARM
    assert result.caps == ("No phone number: capped at warm",)


def test_same_lead_always_gets_the_same_score() -> None:
    assert score_lead(HOT_LEAD, True) == score_lead(HOT_LEAD, True)
