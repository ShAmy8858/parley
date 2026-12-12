"""The owner view's fault switch: makes every CRM call fail, to show retries and alerts."""

from __future__ import annotations

from dataclasses import dataclass

from app.crm.base import CRMClient, CRMContact, CRMDeal, CRMError, CRMNote

SIMULATED_MESSAGE = "Simulated CRM outage: the fault switch in the owner view is on"


@dataclass
class FaultSwitch:
    crm_down: bool = False


class FaultyCRM:
    def __init__(self, inner: CRMClient, switch: FaultSwitch) -> None:
        self._inner = inner
        self._switch = switch
        self.provider = inner.provider
        self.label = inner.label

    def _check(self) -> None:
        if self._switch.crm_down:
            raise CRMError(SIMULATED_MESSAGE)

    async def upsert_contact(self, contact: CRMContact) -> str:
        self._check()
        return await self._inner.upsert_contact(contact)

    async def upsert_deal(self, deal: CRMDeal, contact_id: str, existing_id: str | None) -> str:
        self._check()
        return await self._inner.upsert_deal(deal, contact_id, existing_id)

    async def upsert_note(
        self, note: CRMNote, contact_id: str, deal_id: str, existing_id: str | None
    ) -> str:
        self._check()
        return await self._inner.upsert_note(note, contact_id, deal_id, existing_id)
