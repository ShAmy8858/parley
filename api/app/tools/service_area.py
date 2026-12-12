"""lookup_service_area: which city a visitor means, and whether Roshni Solar installs there."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Canonical name -> aliases as visitors type them. Roshni Solar (fictional) installs
# around Islamabad and Rawalpindi.
SERVICE_AREA: dict[str, tuple[str, ...]] = {
    "Islamabad": ("islamabad", "isloo", "isb", "isl", "islamabad capital", "ict"),
    "Rawalpindi": ("rawalpindi", "pindi", "rwp", "rawal pindi"),
    "Wah Cantt": ("wah cantt", "wah cantonment"),
    "Taxila": ("taxila",),
    "Gujar Khan": ("gujar khan", "gujarkhan"),
    "Murree": ("murree",),
}

# Cities outside the area that visitors commonly name, so the agent can say so plainly.
OUTSIDE_AREA: dict[str, tuple[str, ...]] = {
    "Lahore": ("lahore", "lhr"),
    "Karachi": ("karachi", "khi"),
    "Faisalabad": ("faisalabad", "fsd", "lyallpur"),
    "Multan": ("multan",),
    "Peshawar": ("peshawar",),
    "Quetta": ("quetta",),
    "Sialkot": ("sialkot",),
    "Gujranwala": ("gujranwala",),
    "Hyderabad": ("hyderabad",),
    "Abbottabad": ("abbottabad", "abbotabad", "atd"),
    "Attock": ("attock",),
    "Jhelum": ("jhelum",),
    "Chakwal": ("chakwal",),
    "Mardan": ("mardan",),
    "Sargodha": ("sargodha",),
    "Bahawalpur": ("bahawalpur",),
    "Sukkur": ("sukkur",),
    "Mirpur": ("mirpur",),
    "Muzaffarabad": ("muzaffarabad",),
}


@dataclass(frozen=True, slots=True)
class CityMatch:
    city: str
    in_area: bool
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class ServiceArea:
    city: str
    in_area: bool | None  # None when the city is not one Parley knows


def _alias_index() -> list[tuple[str, str, bool]]:
    rows = [(alias, city, True) for city, aliases in SERVICE_AREA.items() for alias in aliases]
    rows += [(alias, city, False) for city, aliases in OUTSIDE_AREA.items() for alias in aliases]
    # Longest alias first, so "wah cantt" wins over "wah".
    return sorted(rows, key=lambda row: len(row[0]), reverse=True)


_ALIASES = _alias_index()
_PATTERNS = [
    (re.compile(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", re.IGNORECASE), city, in_area)
    for alias, city, in_area in _ALIASES
]


def find_city(text: str) -> CityMatch | None:
    best: CityMatch | None = None
    for pattern, city, in_area in _PATTERNS:
        match = pattern.search(text)
        if match and (best is None or match.start() < best.start):
            best = CityMatch(city=city, in_area=in_area, start=match.start(), end=match.end())
    return best


def lookup_service_area(city_text: str) -> ServiceArea:
    """Canonicalise a city name and say whether it is in the service area."""
    cleaned = " ".join(city_text.split()).strip(" .,")
    match = find_city(cleaned)
    if match:
        return ServiceArea(city=match.city, in_area=match.in_area)
    return ServiceArea(city=cleaned.title(), in_area=None)


def service_area_names() -> list[str]:
    return list(SERVICE_AREA)
