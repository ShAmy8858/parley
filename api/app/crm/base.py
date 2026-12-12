"""The CRM interface. HubSpot is one implementation; moving CRMs is one new class."""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict


class CRMContact(BaseModel):
    model_config = ConfigDict(frozen=True)

    phone_e164: str
    firstname: str | None = None
    lastname: str | None = None
    city: str | None = None


class CRMDeal(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    tier: Literal["hot", "warm", "cold"]
    amount_pkr: int | None = None
    description: str


class CRMNote(BaseModel):
    model_config = ConfigDict(frozen=True)

    html: str
    timestamp: str  # ISO 8601, UTC


class CRMSyncPayload(BaseModel):
    """What the outbox stores for one CRM write: a snapshot taken when the lead changed."""

    model_config = ConfigDict(frozen=True)

    ref: str
    contact: CRMContact
    deal: CRMDeal
    note: CRMNote


class CRMError(Exception):
    """A CRM call failed. The message is safe to show in the owner view."""


class CRMClient(Protocol):
    provider: str
    label: str

    async def upsert_contact(self, contact: CRMContact) -> str: ...

    async def upsert_deal(self, deal: CRMDeal, contact_id: str, existing_id: str | None) -> str: ...

    async def upsert_note(
        self, note: CRMNote, contact_id: str, deal_id: str, existing_id: str | None
    ) -> str: ...
