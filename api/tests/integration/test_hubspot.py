"""HubSpotClient against a fake HubSpot (httpx.MockTransport): request shapes and errors."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.crm.base import CRMContact, CRMDeal, CRMError, CRMNote
from app.crm.hubspot import DEAL_TO_CONTACT, NOTE_TO_CONTACT, NOTE_TO_DEAL, HubSpotClient

TOKEN = "pat-na1-secret-token"
STAGES = {"hot": "qualifiedtobuy", "warm": "appointmentscheduled", "cold": "appointmentscheduled"}


def make_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[HubSpotClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    http = httpx.AsyncClient(transport=httpx.MockTransport(record))
    return HubSpotClient(TOKEN, http, pipeline="default", stages=STAGES, timeout_seconds=5), seen


def body(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content)


CONTACT = CRMContact(
    phone_e164="+923001234567", firstname="Ayesha", lastname="Khan", city="Islamabad"
)
DEAL = CRMDeal(
    name="Roshni Solar: Ayesha Khan (P-ABC123)", tier="hot", amount_pkr=980_000, description="d"
)
NOTE = CRMNote(html="<p>hi</p>", timestamp="2026-12-01T09:00:00+00:00")


async def test_contact_is_created_when_search_finds_nothing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": []})
        return httpx.Response(201, json={"id": "101"})

    client, seen = make_client(handler)
    assert await client.upsert_contact(CONTACT) == "101"
    search, create = seen
    assert search.headers["Authorization"] == f"Bearer {TOKEN}"
    filters = body(search)["filterGroups"][0]["filters"][0]
    assert filters == {"propertyName": "phone", "operator": "EQ", "value": "+923001234567"}
    assert create.method == "POST"
    assert body(create)["properties"]["lifecyclestage"] == "lead"


async def test_contact_is_updated_when_the_phone_exists() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": [{"id": "77"}]})
        return httpx.Response(200, json={"id": "77"})

    client, seen = make_client(handler)
    assert await client.upsert_contact(CONTACT) == "77"
    assert seen[1].method == "PATCH" and seen[1].url.path == "/crm/v3/objects/contacts/77"
    assert "lifecyclestage" not in body(seen[1])["properties"]


async def test_deal_goes_to_the_tier_stage_with_the_contact() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": []})
        return httpx.Response(201, json={"id": "900"})

    client, seen = make_client(handler)
    assert await client.upsert_deal(DEAL, "101", existing_id=None) == "900"
    created = body(seen[-1])
    assert created["properties"]["dealstage"] == "qualifiedtobuy"
    assert created["properties"]["pipeline"] == "default"
    assert created["properties"]["amount"] == "980000"
    assert created["associations"][0]["to"] == {"id": "101"}
    assert created["associations"][0]["types"][0]["associationTypeId"] == DEAL_TO_CONTACT


async def test_deleted_deal_is_recreated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "PATCH":
            return httpx.Response(404, json={"message": "not found"})
        return httpx.Response(201, json={"id": "901"})

    client, _ = make_client(handler)
    assert await client.upsert_deal(DEAL, "101", existing_id="900") == "901"


async def test_note_is_associated_with_contact_and_deal() -> None:
    client, seen = make_client(lambda _: httpx.Response(201, json={"id": "5"}))
    assert await client.upsert_note(NOTE, "101", "900", existing_id=None) == "5"
    types = [item["types"][0]["associationTypeId"] for item in body(seen[0])["associations"]]
    assert types == [NOTE_TO_CONTACT, NOTE_TO_DEAL]


async def test_auth_failure_is_a_crm_error_without_the_token() -> None:
    client, _ = make_client(
        lambda _: httpx.Response(401, json={"message": "Authentication credentials not found."})
    )
    with pytest.raises(CRMError) as error:
        await client.upsert_contact(CONTACT)
    assert "401" in str(error.value)
    assert TOKEN not in str(error.value)


async def test_timeout_is_a_crm_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    client, _ = make_client(handler)
    with pytest.raises(CRMError, match="timed out"):
        await client.upsert_note(NOTE, "1", "2", existing_id=None)
