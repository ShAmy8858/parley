import pytest

from app.domain.lead import PropertyType
from app.tools.estimate import COST_PKR_PER_KW, MIN_SYSTEM_KW, estimate_system
from app.tools.service_area import find_city, lookup_service_area


def test_demo_estimate() -> None:
    estimate = estimate_system(45_000, PropertyType.HOUSE)
    # 45,000 / 55 = 818 units; 818 / (30 x 4) = 6.8 kW -> 7 kW
    assert estimate.monthly_units == 818
    assert estimate.system_kw == 7
    assert estimate.cost_pkr == 7 * COST_PKR_PER_KW
    assert estimate.monthly_saving_pkr == 36_000
    assert estimate.payback_years == 2.3
    assert "PKR 55 a unit" in estimate.assumptions


def test_small_bill_gets_the_minimum_system() -> None:
    assert estimate_system(3_000, PropertyType.HOUSE).system_kw == MIN_SYSTEM_KW


def test_commercial_tariff_is_used_for_shops() -> None:
    shop = estimate_system(65_000, PropertyType.SHOP)
    assert shop.tariff_pkr_per_kwh == 65
    assert shop.monthly_units == 1_000


def test_system_size_is_capped() -> None:
    assert estimate_system(5_000_000, PropertyType.FACTORY).system_kw == 100


def test_bill_must_be_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        estimate_system(0, PropertyType.HOUSE)


@pytest.mark.parametrize(
    ("text", "city", "in_area"),
    [
        ("Islamabad", "Islamabad", True),
        ("isb", "Islamabad", True),
        ("F-11, Islamabad", "Islamabad", True),
        ("pindi", "Rawalpindi", True),
        ("Wah Cantt", "Wah Cantt", True),
        ("lahore", "Lahore", False),
        ("Karachi mein", "Karachi", False),
        ("Fateh Jang", "Fateh Jang", None),
    ],
)
def test_lookup_service_area(text: str, city: str, in_area: bool | None) -> None:
    result = lookup_service_area(text)
    assert (result.city, result.in_area) == (city, in_area)


def test_find_city_ignores_words_inside_other_words() -> None:
    assert find_city("khisak") is None
    assert find_city("wah bhai wah") is None
