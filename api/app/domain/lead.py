"""The lead schema: the seven fields a salesperson needs, and their value types."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import StrEnum


class Field(StrEnum):
    MONTHLY_BILL = "monthly_bill_pkr"
    ROOF = "roof_ownership"
    PROPERTY = "property_type"
    CITY = "city"
    TIMELINE = "timeline"
    NAME = "name"
    PHONE = "phone"


class RoofOwnership(StrEnum):
    OWN = "own"
    RENTED = "rented"
    SHARED = "shared"


class PropertyType(StrEnum):
    HOUSE = "house"
    SHOP = "shop"
    OFFICE = "office"
    FACTORY = "factory"
    OTHER = "other"


class Timeline(StrEnum):
    WITHIN_1_MONTH = "within_1_month"
    MONTHS_1_3 = "1_3_months"
    MONTHS_3_6 = "3_6_months"
    LATER = "later"


# The order the agent asks in. The bill comes first because the estimate needs it
# and because it is the question a visitor most often answers unprompted.
COLLECTION_ORDER: tuple[Field, ...] = (
    Field.MONTHLY_BILL,
    Field.ROOF,
    Field.PROPERTY,
    Field.CITY,
    Field.TIMELINE,
    Field.NAME,
    Field.PHONE,
)

# Once these are known the estimate is shown, before timeline, name and phone.
ESTIMATE_AFTER: frozenset[Field] = frozenset(
    {Field.MONTHLY_BILL, Field.ROOF, Field.PROPERTY, Field.CITY}
)

MIN_BILL_PKR = 500
MAX_BILL_PKR = 5_000_000
MAX_NAME_LENGTH = 60


@dataclass(frozen=True, slots=True)
class LeadFields:
    monthly_bill_pkr: int | None = None
    roof_ownership: RoofOwnership | None = None
    property_type: PropertyType | None = None
    city: str | None = None
    timeline: Timeline | None = None
    name: str | None = None
    phone: str | None = None  # E.164, for example +923001234567

    def get(self, field: Field) -> object | None:
        value: object | None = getattr(self, field.value)
        return value

    def with_values(self, values: Mapping[Field, object]) -> LeadFields:
        if not values:
            return self
        return replace(self, **{field.value: value for field, value in values.items()})

    def missing(self) -> list[Field]:
        return [field for field in COLLECTION_ORDER if self.get(field) is None]

    def captured(self) -> frozenset[Field]:
        return frozenset(field for field in COLLECTION_ORDER if self.get(field) is not None)

    @property
    def is_complete(self) -> bool:
        return not self.missing()
