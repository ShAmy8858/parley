"""A deterministic extractor for English and Roman Urdu.

It runs on every message. When a model is configured its fields fill gaps the model
left; when no model is available (no key, quota spent, provider down) it is the whole
extractor, and the conversation still works, more stiffly.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from app.domain.lead import MAX_NAME_LENGTH, Field, PropertyType, RoofOwnership, Timeline
from app.domain.phone import find_phone
from app.extraction.amounts import find_amount
from app.extraction.types import Evidence, Extraction, Intent, Language
from app.tools.service_area import find_city

Keep = Callable[[Field, object, int, int], None]


def _phrases(*words: str) -> re.Pattern[str]:
    alternation = "|".join(sorted((re.escape(w) for w in words), key=len, reverse=True))
    return re.compile(rf"(?<![a-z])(?:{alternation})(?![a-z])", re.IGNORECASE)


BILL_CONTEXT = _phrases(
    "bill",
    "bil",
    "bijli",
    "bijlee",
    "electricity",
    "light ka",
    "wapda",
    "iesco",
    "lesco",
    "k-electric",
    "kelectric",
    "mahana",
    "monthly",
    "per month",
    "a month",
    "every month",
    "har mahine",
    "mahine ka",
)

PROPERTY_WORDS: dict[PropertyType, re.Pattern[str]] = {
    PropertyType.HOUSE: _phrases(
        "house",
        "home",
        "ghar",
        "gher",
        "makan",
        "makaan",
        "bungalow",
        "kothi",
        "villa",
        "residence",
        "residential",
        "flat",
        "apartment",
        "portion",
    ),
    PropertyType.SHOP: _phrases("shop", "dukan", "dukaan", "dokan", "store", "mart"),
    PropertyType.OFFICE: _phrases("office", "daftar", "dafter"),
    PropertyType.FACTORY: _phrases(
        "factory",
        "karkhana",
        "mill",
        "warehouse",
        "godown",
        "industry",
        "industrial",
    ),
    PropertyType.OTHER: _phrases(
        "school",
        "masjid",
        "mosque",
        "clinic",
        "hospital",
        "farm",
        "tubewell",
        "tube well",
        "hotel",
        "restaurant",
    ),
}

ROOF_CONTEXT = _phrases("roof", "chhat", "chat", "chath", "chatt", "ghar", "makan", "building")
ROOF_OWN = _phrases(
    "own",
    "owner",
    "owned",
    "apni",
    "apna",
    "apne",
    "khud ki",
    "khud ka",
    "malik",
    "hamari",
    "hamara",
    "meri apni",
    "mera apna",
    "my own",
    "mine",
)
ROOF_RENTED = _phrases(
    "rent",
    "rented",
    "renting",
    "on rent",
    "kiraye",
    "kiraya",
    "kiraaye",
    "kiraey",
    "kiraye par",
    "kiraye pe",
    "tenant",
    "kirayedar",
)
ROOF_SHARED = _phrases(
    "shared",
    "shared roof",
    "apartment",
    "flat",
    "plaza",
    "common roof",
    "building ki chhat",
    "mushtarka",
    "mushtarik",
    "sanjhi",
    "sanjha",
)

TIMELINE_STRONG: tuple[tuple[Timeline, re.Pattern[str]], ...] = (
    (
        Timeline.LATER,
        _phrases(
            "abhi nahi",
            "not now",
            "next year",
            "agle saal",
            "agle sal",
            "later",
            "baad mein",
            "baad me",
            "just looking",
            "just checking",
            "sirf maloomat",
            "info only",
            "exploring",
            "not sure",
            "pata nahi",
            "soch rahe",
            "soch raha",
            "soch rahi",
            "thinking about it",
            "no rush",
            "koi jaldi nahi",
        ),
    ),
    (
        Timeline.WITHIN_1_MONTH,
        _phrases(
            "this month",
            "is mahine",
            "isi mahine",
            "is mahinay",
            "this week",
            "is hafte",
            "next week",
            "agle hafte",
            "asap",
            "as soon as possible",
            "foran",
            "fauran",
            "jald az jald",
            "immediately",
            "right away",
            "within a month",
            "ek mahine",
            "one month",
            "few weeks",
            "do hafte",
        ),
    ),
    (
        Timeline.MONTHS_1_3,
        _phrases(
            "next month",
            "agle mahine",
            "agle mahinay",
            "couple of months",
            "do mahine",
            "teen mahine",
            "do teen mahine",
            "2 se 3 mahine",
            "two months",
            "three months",
        ),
    ),
    (
        Timeline.MONTHS_3_6,
        _phrases(
            "few months",
            "kuch mahine",
            "chhe mahine",
            "che mahine",
            "chay mahine",
            "char mahine",
            "panch mahine",
            "six months",
            "within six months",
            "four months",
        ),
    ),
)
TIMELINE_WEAK = _phrases("abhi", "jaldi", "jald", "soon", "now")
INSTALL_CONTEXT = _phrases(
    "lagwana",
    "lagwani",
    "lagwa",
    "lagana",
    "lagani",
    "install",
    "installation",
    "chahiye",
    "chahye",
    "karwana",
    "karwani",
    "want",
    "need",
    "lagwaun",
    "lagwain",
)
TIMELINE_NUMBER = re.compile(
    r"(\d+)\s*(?:-|to|se)?\s*(\d+)?\s*(months?|mahine|mahina|maheene|mahinay|weeks?|hafte|hafta|haftay)",
    re.IGNORECASE,
)

NAME_PATTERN = re.compile(
    r"(?:my name is|my name's|name is|this is|mera naam|mera nam|naam|i am|i'm|im|main)\s+"
    r"(?P<name>[a-z][a-z.'-]*(?:\s+[a-z][a-z.'-]*){0,3}?)"
    r"\s*(?=hai\b|he\b|hay\b|hy\b|hoon\b|hun\b|hu\b|bol\b|and\b|aur\b|,|\.|!|$)",
    re.IGNORECASE,
)
NAME_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "in",
        "from",
        "at",
        "here",
        "interested",
        "looking",
        "planning",
        "thinking",
        "calling",
        "not",
        "sure",
        "going",
        "trying",
        "want",
        "wanted",
        "need",
        "just",
        "also",
        "bhi",
        "soch",
        "raha",
        "rahi",
        "rahe",
        "chahta",
        "chahti",
        "se",
        "ka",
        "ki",
        "ke",
        "ko",
        "mein",
        "me",
        "main",
        "yahan",
        "wahan",
        "solar",
        "bill",
        "bijli",
        "ghar",
        "house",
        "shop",
        "office",
        "factory",
        "own",
        "rent",
        "yes",
        "no",
        "haan",
        "nahi",
        "ji",
        "ok",
        "okay",
        "theek",
        "thik",
        "sahi",
        "hello",
        "hi",
        "salam",
        "owner",
        "tenant",
        "kiraye",
        "apna",
        "apni",
        "good",
        "fine",
        "well",
        "busy",
        "home",
        "ready",
        "happy",
        "for",
        "my",
        "our",
        "your",
        "is",
        "it",
        "to",
        "of",
        "on",
        "with",
        "about",
        "regarding",
        "inquiry",
        "query",
        "question",
        "we",
        "us",
        "they",
        "he",
        "she",
        "you",
        "there",
        "their",
        "this",
        "that",
        "what",
        "how",
        "when",
        "roof",
        "chhat",
        "electricity",
        "bijlee",
        "lagwana",
        "install",
        "installation",
    ]
)
HONORIFICS = frozenset(
    [
        "mr",
        "mrs",
        "ms",
        "miss",
        "dr",
        "sahab",
        "sahib",
        "saab",
        "ji",
        "bhai",
        "baji",
        "madam",
        "sir",
    ]
)

HUMAN_REQUEST = _phrases(
    "human",
    "real person",
    "a person",
    "insaan",
    "insan",
    "banda",
    "bande se",
    "salesperson",
    "sales person",
    "representative",
    "kisi se baat",
    "baat karni hai",
    "baat karwa",
    "baat karao",
    "talk to someone",
    "speak to someone",
    "talk to a",
    "speak to a",
    "agent se baat",
    "manager se",
)
AFFIRM_WORDS = frozenset(
    [
        "yes",
        "yeah",
        "yep",
        "yup",
        "haan",
        "han",
        "haa",
        "ha",
        "ji",
        "jee",
        "g",
        "sahi",
        "theek",
        "thik",
        "correct",
        "right",
        "ok",
        "okay",
        "okk",
        "done",
        "bilkul",
        "confirm",
        "confirmed",
        "sure",
    ]
)
DENY_WORDS = frozenset(
    ["no", "nope", "nah", "nahi", "nahin", "nai", "na", "galat", "wrong", "incorrect"]
)
GREETING = _phrases(
    "hi",
    "hello",
    "hey",
    "salam",
    "salaam",
    "assalam",
    "assalamualaikum",
    "assalam o alaikum",
    "aoa",
    "asalam",
    "slam",
    "good morning",
    "good evening",
)
QUESTION_START = re.compile(
    r"^\s*(how|what|when|where|why|which|do you|does|can you|could you|is it|are you|kya|kitna|"
    r"kitni|kitne|kaise|kab|kahan|kyun|kyon|konsa|kaun)\b",
    re.IGNORECASE,
)

ROMAN_URDU_MARKERS = frozenset(
    [
        "hai",
        "hain",
        "hy",
        "ka",
        "ki",
        "ke",
        "ko",
        "se",
        "mein",
        "mai",
        "mera",
        "meri",
        "mere",
        "apna",
        "apni",
        "aap",
        "ap",
        "kya",
        "kitna",
        "kitni",
        "nahi",
        "nahin",
        "haan",
        "ji",
        "bhi",
        "aur",
        "kar",
        "karna",
        "karni",
        "karwana",
        "chahiye",
        "chahye",
        "lagwana",
        "lagana",
        "lagwani",
        "bijli",
        "hazar",
        "hazaar",
        "mahine",
        "mahina",
        "ghar",
        "chhat",
        "kiraye",
        "theek",
        "thik",
        "shukriya",
        "salam",
        "abhi",
        "hoon",
        "hun",
        "tha",
        "thi",
        "raha",
        "rahi",
        "wala",
        "wali",
        "sirf",
        "hamara",
        "hamari",
        "yeh",
        "woh",
        "par",
        "pe",
        "jaldi",
        "kab",
        "kaise",
    ]
)
# Words that only English sentences use. Words shared with Roman Urdu ("is" as in "is
# mahine", "to", "me", "hi", "bill") are left out on purpose.
ENGLISH_MARKERS = frozenset(
    [
        "a",
        "an",
        "the",
        "am",
        "are",
        "was",
        "were",
        "be",
        "it",
        "it's",
        "its",
        "i",
        "i'm",
        "im",
        "my",
        "we",
        "our",
        "you",
        "your",
        "this",
        "that",
        "of",
        "in",
        "on",
        "for",
        "with",
        "and",
        "or",
        "about",
        "around",
        "yes",
        "yeah",
        "no",
        "not",
        "please",
        "thanks",
        "thank",
        "hello",
        "own",
        "owned",
        "rented",
        "rent",
        "renting",
        "house",
        "home",
        "shop",
        "office",
        "factory",
        "month",
        "months",
        "monthly",
        "week",
        "weeks",
        "year",
        "years",
        "next",
        "soon",
        "now",
        "only",
        "just",
        "name",
        "number",
        "call",
        "want",
        "need",
        "would",
        "like",
        "how",
        "what",
        "when",
        "much",
        "cost",
        "roof",
        "building",
        "per",
        "landlord",
        "looking",
        "rupees",
    ]
)

_URDU_SCRIPT = re.compile(r"[؀-ۿ]")
_TOKEN = re.compile(r"[a-z']+", re.IGNORECASE)


def _words(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN.findall(text)]


def detect_language(text: str) -> Language | None:
    """The message's language, or None when it carries no sign of either.

    A bare name, city or number ("Usman Tariq", "Islamabad") says nothing about the language,
    so the conversation keeps the one it had instead of flipping to English.
    """
    if _URDU_SCRIPT.search(text):
        return Language.ROMAN_UR
    tokens = _words(text)
    urdu = sum(1 for token in tokens if token in ROMAN_URDU_MARKERS)
    english = sum(1 for token in tokens if token in ENGLISH_MARKERS)
    if urdu >= 2 or (urdu >= 1 and english == 0):
        return Language.ROMAN_UR
    if english >= 1:
        return Language.EN
    return None


def _first(pattern: re.Pattern[str], text: str) -> re.Match[str] | None:
    return pattern.search(text)


def _clean_name(raw: str) -> str | None:
    tokens = [token.strip(".'-") for token in raw.split()]
    while tokens and tokens[0].lower() in HONORIFICS:
        tokens = tokens[1:]
    while tokens and tokens[-1].lower() in HONORIFICS:
        tokens = tokens[:-1]
    if not tokens or len(tokens) > 4:
        return None
    if any(token.lower() in NAME_STOPWORDS for token in tokens):
        return None
    if any(find_city(token) for token in tokens):
        return None
    name = " ".join(token.capitalize() for token in tokens)
    if not 2 <= len(name) <= MAX_NAME_LENGTH:
        return None
    return name


def _bare_name(message: str) -> tuple[str, int, int] | None:
    stripped = message.strip().strip(".!")
    if not re.fullmatch(r"[A-Za-z][A-Za-z.' -]{0,58}", stripped):
        return None
    name = _clean_name(stripped)
    if name is None:
        return None
    start = message.find(stripped)
    return name, start, start + len(stripped)


def _intent(text: str, has_fields: bool) -> Intent:
    tokens = _words(text)
    if _first(HUMAN_REQUEST, text):
        return Intent.REQUEST_HUMAN
    if has_fields:
        return Intent.PROVIDE_INFO
    if "?" in text or QUESTION_START.search(text):
        return Intent.ASK_QUESTION
    if tokens and (tokens[0] in DENY_WORDS or "galat" in tokens):
        return Intent.DENY
    if tokens and tokens[0] in AFFIRM_WORDS:
        return Intent.AFFIRM
    if _first(GREETING, text):
        return Intent.GREETING
    return Intent.OTHER


class RuleExtractor:
    name = "rules"

    def extract(self, message: str, awaiting: Field | None) -> Extraction:
        text = message
        found: dict[Field, Evidence] = {}

        def keep(field: Field, value: object, start: int, end: int) -> None:
            if field not in found:
                found[field] = Evidence(field, value, text[start:end], start, end)

        phone = find_phone(text)
        if phone:
            keep(Field.PHONE, phone.e164, phone.start, phone.end)

        bill_context = bool(_first(BILL_CONTEXT, text)) or awaiting is Field.MONTHLY_BILL
        amount = find_amount(text, allow_bare=bill_context)
        if amount and not (phone and phone.start <= amount.start < phone.end):
            keep(Field.MONTHLY_BILL, amount.amount, amount.start, amount.end)

        city = find_city(text)
        if city:
            keep(Field.CITY, city.city, city.start, city.end)

        self._property(text, keep)
        self._roof(text, awaiting, keep)
        self._timeline(text, awaiting, keep)
        self._name(text, awaiting, keep)

        if awaiting is Field.CITY and Field.CITY not in found:
            bare = _bare_city(text)
            if bare:
                keep(Field.CITY, *bare)

        intent = _intent(text, has_fields=bool(found))
        if intent is Intent.REQUEST_HUMAN and found and awaiting is Field.PHONE:
            intent = Intent.PROVIDE_INFO
        question = text.strip() if ("?" in text or QUESTION_START.search(text)) else None
        return Extraction(
            evidence=tuple(found.values()),
            intent=intent,
            language=detect_language(text),
            question=question,
            extractor=self.name,
        )

    @staticmethod
    def _property(text: str, keep: Keep) -> None:
        best: tuple[int, PropertyType, re.Match[str]] | None = None
        for kind, pattern in PROPERTY_WORDS.items():
            match = pattern.search(text)
            if match and (best is None or match.start() < best[0]):
                best = (match.start(), kind, match)
        if best:
            keep(Field.PROPERTY, best[1], best[2].start(), best[2].end())

    @staticmethod
    def _roof(text: str, awaiting: Field | None, keep: Keep) -> None:
        rented = ROOF_RENTED.search(text)
        if rented:
            keep(Field.ROOF, RoofOwnership.RENTED, rented.start(), rented.end())
            return
        shared = ROOF_SHARED.search(text)
        if shared:
            keep(Field.ROOF, RoofOwnership.SHARED, shared.start(), shared.end())
            return
        context = awaiting is Field.ROOF or bool(ROOF_CONTEXT.search(text))
        own = ROOF_OWN.search(text)
        if own and context:
            keep(Field.ROOF, RoofOwnership.OWN, own.start(), own.end())
            return
        if awaiting is Field.ROOF:
            tokens = _words(text)
            match = re.search(r"[a-z]+", text, re.IGNORECASE)
            if tokens and match and tokens[0] in AFFIRM_WORDS:
                keep(Field.ROOF, RoofOwnership.OWN, match.start(), match.end())
            elif tokens and match and tokens[0] in DENY_WORDS:
                keep(Field.ROOF, RoofOwnership.RENTED, match.start(), match.end())

    @staticmethod
    def _timeline(text: str, awaiting: Field | None, keep: Keep) -> None:
        # "Is mahine ka bill" is this month's bill, not an install date: when the
        # message is about the bill, a timeline needs install words beside it.
        if (
            awaiting is not Field.TIMELINE
            and BILL_CONTEXT.search(text)
            and not INSTALL_CONTEXT.search(text)
        ):
            return
        for timeline, pattern in TIMELINE_STRONG:
            match = pattern.search(text)
            if match:
                keep(Field.TIMELINE, timeline, match.start(), match.end())
                return
        for match in TIMELINE_NUMBER.finditer(text):
            high = int(match.group(2) or match.group(1))
            unit = match.group(3).lower()
            if unit.startswith(("week", "haft")):
                timeline = Timeline.WITHIN_1_MONTH if high <= 4 else Timeline.MONTHS_1_3
            elif high <= 1:
                timeline = Timeline.WITHIN_1_MONTH
            elif high <= 3:
                timeline = Timeline.MONTHS_1_3
            elif high <= 6:
                timeline = Timeline.MONTHS_3_6
            else:
                timeline = Timeline.LATER
            keep(Field.TIMELINE, timeline, match.start(), match.end())
            return
        if awaiting is Field.TIMELINE:
            weak = TIMELINE_WEAK.search(text)
            if weak:
                keep(Field.TIMELINE, Timeline.WITHIN_1_MONTH, weak.start(), weak.end())

    @staticmethod
    def _name(text: str, awaiting: Field | None, keep: Keep) -> None:
        for match in NAME_PATTERN.finditer(text):
            trigger = match.group(0).split()[0].lower()
            if trigger in ("i", "i'm", "im", "main", "this") and awaiting is not Field.NAME:
                # "I am interested" and "main bhi" are not names unless we asked for one.
                first = match.group("name")
                if not first[:1].isupper():
                    continue
            name = _clean_name(match.group("name"))
            if name:
                keep(Field.NAME, name, match.start("name"), match.end("name"))
                return
        if awaiting is Field.NAME:
            bare = _bare_name(text)
            if bare:
                keep(Field.NAME, *bare)


def _bare_city(text: str) -> tuple[str, int, int] | None:
    stripped = text.strip().strip(".!")
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,40}", stripped):
        return None
    tokens = _words(stripped)
    if len(tokens) > 3 or any(token in NAME_STOPWORDS or token in AFFIRM_WORDS for token in tokens):
        return None
    start = text.find(stripped)
    return " ".join(word.capitalize() for word in stripped.split()), start, start + len(stripped)
