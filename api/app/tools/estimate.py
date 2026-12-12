"""estimate_system: a rough system size and payback from the monthly bill.

Computed here, never by the model. Every constant is a stated demo assumption and is
returned with the estimate so the page can show it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.domain.lead import PropertyType

# Average all-in price of a unit (kWh) on the bill, by property type. Demo assumption.
TARIFF_PKR_PER_KWH: dict[PropertyType, int] = {
    PropertyType.HOUSE: 55,
    PropertyType.SHOP: 65,
    PropertyType.OFFICE: 65,
    PropertyType.FACTORY: 60,
    PropertyType.OTHER: 60,
}
# Units one installed kW produces per day around Islamabad after losses. Demo assumption.
YIELD_KWH_PER_KW_PER_DAY = 4.0
# Installed price per kW for an on-grid system with net metering. Demo assumption.
COST_PKR_PER_KW = 140_000
# Share of the bill the system actually removes (self-use plus net-metering credit).
SAVING_RATIO = 0.8
MIN_SYSTEM_KW = 3
MAX_SYSTEM_KW = 100
DAYS_PER_MONTH = 30


@dataclass(frozen=True, slots=True)
class Estimate:
    system_kw: int
    monthly_units: int
    monthly_generation_kwh: int
    cost_pkr: int
    monthly_saving_pkr: int
    payback_years: float
    tariff_pkr_per_kwh: int
    assumptions: str


def estimate_system(monthly_bill_pkr: int, property_type: PropertyType) -> Estimate:
    if monthly_bill_pkr <= 0:
        raise ValueError("monthly_bill_pkr must be positive")
    tariff = TARIFF_PKR_PER_KWH[property_type]
    monthly_units = monthly_bill_pkr / tariff
    needed_kw = monthly_units / (DAYS_PER_MONTH * YIELD_KWH_PER_KW_PER_DAY)
    system_kw = min(MAX_SYSTEM_KW, max(MIN_SYSTEM_KW, math.ceil(needed_kw)))
    generation = system_kw * YIELD_KWH_PER_KW_PER_DAY * DAYS_PER_MONTH
    offset_units = min(monthly_units, generation)
    monthly_saving = round(offset_units * tariff * SAVING_RATIO)
    cost = system_kw * COST_PKR_PER_KW
    payback_years = round(cost / (monthly_saving * 12), 1) if monthly_saving else float("inf")
    return Estimate(
        system_kw=system_kw,
        monthly_units=round(monthly_units),
        monthly_generation_kwh=round(generation),
        cost_pkr=cost,
        monthly_saving_pkr=monthly_saving,
        payback_years=payback_years,
        tariff_pkr_per_kwh=tariff,
        assumptions=(
            f"Rough figure. Assumes PKR {tariff} a unit, {YIELD_KWH_PER_KW_PER_DAY:g} units "
            f"per kW a day and PKR {COST_PKR_PER_KW:,} per installed kW. A site survey gives "
            "the real number."
        ),
    )
