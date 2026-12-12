"""Pakistani mobile numbers: finding them in text and normalising them to E.164.

The normalised number is the CRM upsert key, so every way a visitor writes the same
number must produce the same string.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# A run of digits with optional +, spaces, dashes, dots or brackets between them.
_CANDIDATE = re.compile(r"(?<![\w+])\+?\(?\d[\d\s().-]{8,18}\d(?!\w)")
_E164_MOBILE = re.compile(r"^\+923\d{9}$")


@dataclass(frozen=True, slots=True)
class PhoneMatch:
    e164: str
    start: int
    end: int


def normalize_phone(raw: str) -> str | None:
    """Return +923XXXXXXXXX for a Pakistani mobile number, or None."""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("0092"):
        digits = digits[2:]
    if digits.startswith("92") and len(digits) == 12:
        candidate = f"+{digits}"
    elif digits.startswith("03") and len(digits) == 11:
        candidate = f"+92{digits[1:]}"
    elif digits.startswith("3") and len(digits) == 10 and raw.lstrip().startswith("+92"):
        candidate = f"+92{digits}"
    else:
        return None
    return candidate if _E164_MOBILE.match(candidate) else None


def find_phone(text: str) -> PhoneMatch | None:
    for match in _CANDIDATE.finditer(text):
        e164 = normalize_phone(match.group(0))
        if e164:
            return PhoneMatch(e164=e164, start=match.start(), end=match.end())
    return None


def display_phone(e164: str) -> str:
    """+923001234567 -> 0300 1234567, the way Pakistanis write it."""
    if not _E164_MOBILE.match(e164):
        return e164
    local = "0" + e164[3:]
    return f"{local[:4]} {local[4:]}"


def mask_phone(e164: str) -> str:
    """For logs: keep the network prefix and the last two digits."""
    if not _E164_MOBILE.match(e164):
        return "***"
    return f"{e164[:6]}*****{e164[-2:]}"
