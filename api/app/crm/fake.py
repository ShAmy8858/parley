"""An in-memory CRM for tests and for running without a HubSpot token."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.crm.base import CRMContact, CRMDeal, CRMError, CRMNote


@dataclass
class FakeCRM:
    provider: str = "demo"
    label: str = "Demo CRM (in memory)"
    contacts: dict[str, CRMContact] = field(default_factory=dict)
    deals: dict[str, tuple[CRMDeal, str]] = field(default_factory=dict)
    notes: dict[str, tuple[CRMNote, str, str]] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)
    fail_next: int = 0
    fail_on: str | None = None

    def _maybe_fail(self, operation: str) -> None:
        self.calls.append(operation)
        if self.fail_next > 0 and (self.fail_on is None or self.fail_on == operation):
            self.fail_next -= 1
            raise CRMError(f"Fake CRM failure during {operation}")

    async def upsert_contact(self, contact: CRMContact) -> str:
        self._maybe_fail("contact")
        for contact_id, existing in self.contacts.items():
            if existing.phone_e164 == contact.phone_e164:
                self.contacts[contact_id] = contact
                return contact_id
        contact_id = f"contact-{len(self.contacts) + 1}"
        self.contacts[contact_id] = contact
        return contact_id

    async def upsert_deal(self, deal: CRMDeal, contact_id: str, existing_id: str | None) -> str:
        self._maybe_fail("deal")
        found = existing_id or next(
            (deal_id for deal_id, (stored, _) in self.deals.items() if stored.name == deal.name),
            None,
        )
        deal_id = found or f"deal-{len(self.deals) + 1}"
        self.deals[deal_id] = (deal, contact_id)
        return deal_id

    async def upsert_note(
        self, note: CRMNote, contact_id: str, deal_id: str, existing_id: str | None
    ) -> str:
        self._maybe_fail("note")
        note_id = existing_id or f"note-{len(self.notes) + 1}"
        self.notes[note_id] = (note, contact_id, deal_id)
        return note_id
