"""HubSpot through a private app token: contacts, deals and notes (CRM v3 objects API)."""

from __future__ import annotations

from typing import Any

import httpx

from app.crm.base import CRMContact, CRMDeal, CRMError, CRMNote

BASE_URL = "https://api.hubapi.com"
# HubSpot-defined association type ids.
DEAL_TO_CONTACT = 3
NOTE_TO_CONTACT = 202
NOTE_TO_DEAL = 214


def _association(to_id: str, type_id: int) -> dict[str, Any]:
    return {
        "to": {"id": to_id},
        "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": type_id}],
    }


class HubSpotClient:
    provider = "hubspot"
    label = "HubSpot"

    def __init__(
        self,
        token: str,
        http: httpx.AsyncClient,
        *,
        pipeline: str,
        stages: dict[str, str],
        timeout_seconds: float,
        base_url: str = BASE_URL,
    ) -> None:
        self._token = token
        self._http = http
        self._pipeline = pipeline
        self._stages = stages
        self._timeout = timeout_seconds
        self._base = base_url.rstrip("/")

    async def _request(
        self, method: str, path: str, operation: str, body: dict[str, Any] | None = None
    ) -> httpx.Response:
        try:
            response = await self._http.request(
                method,
                f"{self._base}{path}",
                json=body,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=self._timeout,
            )
        except httpx.TimeoutException as error:
            raise CRMError(f"HubSpot timed out during {operation}") from error
        except httpx.HTTPError as error:
            raise CRMError(
                f"Could not reach HubSpot during {operation} ({type(error).__name__})"
            ) from error
        if response.status_code >= 400 and response.status_code != 404:
            raise CRMError(
                f"HubSpot returned {response.status_code} during {operation}: "
                f"{self._reason(response)}"
            )
        return response

    @staticmethod
    def _reason(response: httpx.Response) -> str:
        try:
            data = response.json()
        except ValueError:
            return response.reason_phrase
        message = str(data.get("message") or data.get("category") or response.reason_phrase)
        return message[:200]

    @staticmethod
    def _id(response: httpx.Response, operation: str) -> str:
        if response.status_code == 404:
            raise CRMError(f"HubSpot could not find the object during {operation}")
        try:
            return str(response.json()["id"])
        except (ValueError, KeyError) as error:
            raise CRMError(f"HubSpot sent an unexpected response during {operation}") from error

    async def _search_one(
        self, object_type: str, prop: str, value: str, operation: str
    ) -> str | None:
        response = await self._request(
            "POST",
            f"/crm/v3/objects/{object_type}/search",
            operation,
            {
                "filterGroups": [
                    {"filters": [{"propertyName": prop, "operator": "EQ", "value": value}]}
                ],
                "properties": [prop],
                "limit": 1,
            },
        )
        results = response.json().get("results", []) if response.status_code == 200 else []
        return str(results[0]["id"]) if results else None

    async def upsert_contact(self, contact: CRMContact) -> str:
        properties = {
            "phone": contact.phone_e164,
            "firstname": contact.firstname,
            "lastname": contact.lastname,
            "city": contact.city,
        }
        properties = {key: value for key, value in properties.items() if value}
        existing = await self._search_one("contacts", "phone", contact.phone_e164, "contact search")
        if existing:
            response = await self._request(
                "PATCH",
                f"/crm/v3/objects/contacts/{existing}",
                "contact update",
                {"properties": properties},
            )
            if response.status_code != 404:
                return existing
        properties["lifecyclestage"] = "lead"
        response = await self._request(
            "POST", "/crm/v3/objects/contacts", "contact create", {"properties": properties}
        )
        return self._id(response, "contact create")

    async def upsert_deal(self, deal: CRMDeal, contact_id: str, existing_id: str | None) -> str:
        properties: dict[str, Any] = {
            "dealname": deal.name,
            "pipeline": self._pipeline,
            "dealstage": self._stages[deal.tier],
            "description": deal.description,
        }
        if deal.amount_pkr is not None:
            properties["amount"] = str(deal.amount_pkr)
        # The deal name carries the conversation ref, so a lost response on create
        # still finds the deal on retry instead of creating a second one.
        deal_id = existing_id or await self._search_one(
            "deals", "dealname", deal.name, "deal search"
        )
        if deal_id:
            response = await self._request(
                "PATCH",
                f"/crm/v3/objects/deals/{deal_id}",
                "deal update",
                {"properties": properties},
            )
            if response.status_code != 404:
                return deal_id
        response = await self._request(
            "POST",
            "/crm/v3/objects/deals",
            "deal create",
            {"properties": properties, "associations": [_association(contact_id, DEAL_TO_CONTACT)]},
        )
        return self._id(response, "deal create")

    async def upsert_note(
        self, note: CRMNote, contact_id: str, deal_id: str, existing_id: str | None
    ) -> str:
        properties = {"hs_timestamp": note.timestamp, "hs_note_body": note.html}
        if existing_id:
            response = await self._request(
                "PATCH",
                f"/crm/v3/objects/notes/{existing_id}",
                "note update",
                {"properties": properties},
            )
            if response.status_code != 404:
                return existing_id
        response = await self._request(
            "POST",
            "/crm/v3/objects/notes",
            "note create",
            {
                "properties": properties,
                "associations": [
                    _association(contact_id, NOTE_TO_CONTACT),
                    _association(deal_id, NOTE_TO_DEAL),
                ],
            },
        )
        return self._id(response, "note create")
