import random

import pytest

from app.db.models import new_id
from app.domain.lead import COLLECTION_ORDER, Field, LeadFields
from app.domain.money import format_pkr, format_pkr_short
from app.domain.phone import display_phone, find_phone, mask_phone, normalize_phone
from app.domain.ref import conversation_ref
from app.extraction.evidence import locate
from app.outbox.backoff import MAX_DELAY_SECONDS, retry_delay


@pytest.mark.parametrize(
    "raw",
    [
        "03001234567",
        "0300-1234567",
        "0300 1234567",
        "0300 123 4567",
        "+923001234567",
        "+92 300 1234567",
        "92-300-1234567",
        "0092 300 1234567",
        "+92 (300) 1234567",
    ],
)
def test_normalize_phone_accepts_common_formats(raw: str) -> None:
    assert normalize_phone(raw) == "+923001234567"


@pytest.mark.parametrize("raw", ["051-1234567", "1234567", "0300123456", "+44 7700 900123", ""])
def test_normalize_phone_rejects_non_mobiles(raw: str) -> None:
    assert normalize_phone(raw) is None


def test_find_phone_in_a_sentence() -> None:
    text = "mera number 0321-7654321 hai"
    match = find_phone(text)
    assert match is not None
    assert match.e164 == "+923217654321"
    assert text[match.start : match.end] == "0321-7654321"


def test_display_and_mask() -> None:
    assert display_phone("+923001234567") == "0300 1234567"
    assert mask_phone("+923001234567") == "+92300*****67"


def test_money() -> None:
    assert format_pkr(45_000) == "PKR 45,000"
    assert format_pkr_short(980_000) == "PKR 0.98 million"
    assert format_pkr_short(45_000) == "PKR 45,000"


def test_lead_fields_missing_follows_collection_order() -> None:
    fields = LeadFields(monthly_bill_pkr=45_000, city="Islamabad")
    assert fields.missing() == [
        f for f in COLLECTION_ORDER if f not in (Field.MONTHLY_BILL, Field.CITY)
    ]
    assert not fields.is_complete


def test_uuid7_is_time_ordered_and_versioned() -> None:
    first, second = new_id(), new_id()
    assert first.version == 7
    assert first.hex[:12] <= second.hex[:12]


def test_conversation_ref_uses_the_random_tail() -> None:
    conversation_id = new_id()
    assert conversation_ref(conversation_id) == f"P-{conversation_id.hex[-6:].upper()}"


def test_locate_exact_and_loose() -> None:
    message = "Bijli ka bill  45 Hazar ata hai"
    assert locate(message, "ka bill") == (6, 13)
    start, end = locate(message, "45 hazar") or (0, 0)
    assert message[start:end] == "45 Hazar"
    assert locate(message, "60 hazar") is None
    assert locate(message, "  ") is None


def test_backoff_grows_and_caps() -> None:
    rng = random.Random(1)
    delays = [retry_delay(n, 10, rng) for n in range(1, 5)]
    for delay, expected in zip(delays, [10, 40, 160, 640], strict=True):
        assert expected * 0.8 <= delay <= expected * 1.2
    assert retry_delay(20, 10, rng) <= MAX_DELAY_SECONDS * 1.2


def test_backoff_needs_a_failure() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        retry_delay(0, 10, random.Random(1))
