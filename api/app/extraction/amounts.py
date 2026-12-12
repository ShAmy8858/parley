"""Reading a rupee amount out of English or Roman Urdu text."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.lead import MAX_BILL_PKR, MIN_BILL_PKR

ROMAN_URDU_NUMBERS: dict[str, float] = {
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "panch": 5,
    "paanch": 5,
    "chhe": 6,
    "che": 6,
    "chay": 6,
    "chhay": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "das": 10,
    "dus": 10,
    "gyarah": 11,
    "gyara": 11,
    "barah": 12,
    "bara": 12,
    "terah": 13,
    "chaudah": 14,
    "pandrah": 15,
    "pandra": 15,
    "solah": 16,
    "satrah": 17,
    "atharah": 18,
    "unees": 19,
    "bees": 20,
    "pachees": 25,
    "pachis": 25,
    "tees": 30,
    "paintees": 35,
    "pentees": 35,
    "chalees": 40,
    "chalis": 40,
    "chaalis": 40,
    "paintalees": 45,
    "pentalis": 45,
    "paintalis": 45,
    "pachas": 50,
    "pachaas": 50,
    "pachpan": 55,
    "saath": 60,
    "sath": 60,
    "painsath": 65,
    "sattar": 70,
    "pachattar": 75,
    "assi": 80,
    "assee": 80,
    "nabbe": 90,
    "nabbay": 90,
    "dedh": 1.5,
    "derh": 1.5,
    "dairh": 1.5,
    "dhai": 2.5,
    "dhaai": 2.5,
    "sawa": 1.25,
    "paune": 0.75,
    "sau": 100,
}
# "Sawa do lakh" is 2.25 lakh, "sarhe teen" 3.5, "paune do" 1.75.
FRACTION_MODIFIERS: dict[str, float] = {
    "sawa": 0.25,
    "sarhe": 0.5,
    "saarhe": 0.5,
    "sadhe": 0.5,
    "saade": 0.5,
    "paune": -0.25,
}
ENGLISH_UNITS: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
ENGLISH_TENS: dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
THOUSAND_WORDS = r"(?:k|thousand|hazar|hazaar|hzar|hazār|hazr|ہزار)"
LAKH_WORDS = r"(?:lakh|lakhs|lac|lacs|laakh)"
RUPEE_WORDS = r"(?:rs\.?|rupees?|rupay|rupaye|rupe|pkr)"

_WORD_NUMBER = (
    r"(?:(?:"
    + "|".join(FRACTION_MODIFIERS)
    + r")\s+)?(?:"
    + "|".join(sorted(ROMAN_URDU_NUMBERS, key=len, reverse=True))
    + "|(?:"
    + "|".join(ENGLISH_TENS)
    + r")(?:[\s-](?:"
    + "|".join(ENGLISH_UNITS)
    + "))?"
    + "|"
    + "|".join(sorted(ENGLISH_UNITS, key=len, reverse=True))
    + ")"
)

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"(?<![\d.])(\d+(?:\.\d+)?)\s*{LAKH_WORDS}\b", re.I), "lakh"),
    (re.compile(rf"(?<![\d.])(\d+(?:\.\d+)?)\s*{THOUSAND_WORDS}(?![a-z])", re.I), "thousand"),
    (re.compile(rf"\b({_WORD_NUMBER})\s+{LAKH_WORDS}\b", re.I), "word_lakh"),
    (re.compile(rf"\b({_WORD_NUMBER})\s+{THOUSAND_WORDS}(?![a-z])", re.I), "word_thousand"),
    (re.compile(rf"{RUPEE_WORDS}\s*(\d{{1,3}}(?:,\d{{3}})+|\d+)(?![\d,])", re.I), "plain"),
    (
        re.compile(
            rf"(?<![\d,])(\d{{1,3}}(?:,\d{{3}})+|\d+)\s*/?-?\s*{RUPEE_WORDS}(?![a-z])", re.I
        ),
        "plain",
    ),
)
_BARE = re.compile(r"(?<![\d,+])(\d{1,3}(?:,\d{3})+|\d{3,7})(?![\d,])")
_UNITS_AFTER = re.compile(r"^\s*(?:units?|kwh|kw|watt|w\b|months?|mahine|saal|years?|%)", re.I)


@dataclass(frozen=True, slots=True)
class AmountMatch:
    amount: int
    start: int
    end: int


def _word_value(words: str) -> float | None:
    cleaned = words.lower().replace("-", " ").split()
    if len(cleaned) == 2 and cleaned[0] in FRACTION_MODIFIERS:
        base = _word_value(cleaned[1])
        return base + FRACTION_MODIFIERS[cleaned[0]] if base and base >= 1 else None
    if len(cleaned) == 1 and cleaned[0] in ROMAN_URDU_NUMBERS:
        return ROMAN_URDU_NUMBERS[cleaned[0]]
    total = 0
    for word in cleaned:
        if word in ENGLISH_TENS:
            total += ENGLISH_TENS[word]
        elif word in ENGLISH_UNITS:
            total += ENGLISH_UNITS[word]
        else:
            return None
    return total or None


def _in_range(amount: float) -> bool:
    return MIN_BILL_PKR <= amount <= MAX_BILL_PKR


def find_amount(text: str, *, allow_bare: bool) -> AmountMatch | None:
    """The first rupee amount in the text, in whole rupees.

    A bare number such as "45000" counts only when the caller knows the visitor is
    talking about the bill (``allow_bare``), because the same digits could be anything.
    """
    for pattern, kind in _PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(1)
            if _UNITS_AFTER.match(text[match.end() :]):
                continue
            if kind == "lakh":
                amount = float(raw) * 100_000
            elif kind == "thousand":
                amount = float(raw) * 1_000
            elif kind in ("word_lakh", "word_thousand"):
                value = _word_value(raw)
                if value is None:
                    continue
                amount = value * (100_000 if kind == "word_lakh" else 1_000)
            else:
                amount = float(raw.replace(",", ""))
            if _in_range(amount):
                return AmountMatch(round(amount), match.start(), match.end())
    if allow_bare:
        for match in _BARE.finditer(text):
            digits = match.group(1).replace(",", "")
            if digits.startswith("03") and len(digits) >= 10:
                continue
            if _UNITS_AFTER.match(text[match.end() :]):
                continue
            amount = float(digits)
            if _in_range(amount):
                return AmountMatch(round(amount), match.start(), match.end())
    return None
