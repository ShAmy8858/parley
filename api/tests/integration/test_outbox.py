"""The outbox: CRM writes are idempotent, retried, dead-lettered with an alert, never lost."""

import asyncio
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from app.alerts.sinks import MemorySink
from app.container import Container
from app.crm.base import CRMContact
from app.crm.fake import FakeCRM
from app.crm.faulty import SIMULATED_MESSAGE
from app.db.models import Lead, OutboxItem
from tests.conftest import ChatSession, Clock

CONVERSATION = [
    "bill 45k, apna ghar hai Islamabad mein",
    "ghar",
    "is mahine",
    "Ayesha Khan",
    "0300 1234567",
    "yes",
]


async def complete_lead(chat: ChatSession) -> dict[str, Any]:
    events: list[tuple[str, dict[str, Any]]] = []
    for message in CONVERSATION:
        events = await chat.say(message)
    lead = ChatSession.lead(events)
    assert lead["phase"] == "HANDOFF", lead
    return lead


async def rows(container: Container) -> dict[str, OutboxItem]:
    async with container.sessions() as session:
        items = (await session.scalars(select(OutboxItem))).all()
    return {item.kind: item for item in items}


async def test_drain_writes_contact_deal_and_note_once(
    chat: ChatSession, container: Container, crm: FakeCRM, alerts: MemorySink
) -> None:
    await complete_lead(chat)
    report = await container.worker.drain()
    assert (report.claimed, report.done) == (2, 2)

    assert len(crm.contacts) == len(crm.deals) == len(crm.notes) == 1
    contact = next(iter(crm.contacts.values()))
    assert contact.phone_e164 == "+923001234567"
    assert (contact.firstname, contact.lastname, contact.city) == ("Ayesha", "Khan", "Islamabad")
    deal, _ = next(iter(crm.deals.values()))
    assert deal.tier == "hot" and deal.amount_pkr == 980_000
    note, contact_id, deal_id = next(iter(crm.notes.values()))
    assert (contact_id, deal_id) == ("contact-1", "deal-1")
    assert "Visitor:</strong> bill 45k" in note.html

    assert [alert.title for alert in alerts.sent] == ["Hot lead: Ayesha Khan"]

    lead = (
        await chat.client.get(
            f"/conversations/{chat.conversation_id}/lead",
            headers={"X-Conversation-Token": chat.token or ""},
        )
    ).json()
    assert lead["crm"]["status"] == "written"
    assert (lead["crm"]["contact_id"], lead["crm"]["deal_id"]) == ("contact-1", "deal-1")

    again = await container.worker.drain()
    assert again.claimed == 0
    assert crm.calls == ["contact", "deal", "note"]


async def test_retry_resumes_after_the_failed_step(
    chat: ChatSession, container: Container, crm: FakeCRM, clock: Clock
) -> None:
    await complete_lead(chat)
    crm.fail_next, crm.fail_on = 1, "deal"

    report = await container.worker.drain()
    assert report.retrying == 1
    sync = (await rows(container))["crm_sync"]
    assert sync.status == "pending" and sync.attempts == 1
    assert sync.result == {"contact_id": "contact-1"}
    assert "deal" in (sync.last_error or "")

    assert (await container.worker.drain()).claimed == 0, "not due until the backoff passes"
    clock.advance(60)
    assert (await container.worker.drain()).done == 1
    assert crm.calls == ["contact", "deal", "deal", "note"], "the contact is not written twice"
    assert len(crm.contacts) == 1


async def test_killing_the_crm_mid_run_alerts_and_loses_nothing(
    chat: ChatSession, container: Container, crm: FakeCRM, alerts: MemorySink, clock: Clock
) -> None:
    await complete_lead(chat)
    container.faults.crm_down = True

    for _ in range(container.settings.outbox_max_attempts):
        await container.worker.drain()
        clock.advance(3600)

    sync = (await rows(container))["crm_sync"]
    assert sync.status == "dead"
    assert sync.last_error == SIMULATED_MESSAGE
    dead_letters = [alert for alert in alerts.sent if "failed after" in alert.title]
    assert len(dead_letters) == 1
    assert "safe in Parley's database" in " ".join(dead_letters[0].lines)
    assert crm.contacts == {}

    async with container.sessions() as session:
        lead = await session.scalar(select(Lead))
    assert lead is not None and lead.phone_e164 == "+923001234567", "the lead itself is intact"

    container.faults.crm_down = False
    await container.worker.retry(sync.id)
    assert (await container.worker.drain()).done == 1
    assert len(crm.contacts) == 1


async def test_admin_retry_endpoint(
    chat: ChatSession,
    client: httpx.AsyncClient,
    container: Container,
    crm: FakeCRM,
    clock: Clock,
    admin_headers: dict[str, str],
) -> None:
    await complete_lead(chat)
    container.faults.crm_down = True
    for _ in range(container.settings.outbox_max_attempts):
        await container.worker.drain()
        clock.advance(3600)
    sync = (await rows(container))["crm_sync"]

    listed = (await client.get("/admin/outbox?status=dead", headers=admin_headers)).json()
    assert [item["id"] for item in listed["items"]] == [str(sync.id)]
    assert listed["items"][0]["lead_name"] == "Ayesha Khan"

    # Still down: the retry runs at once and reports the new failure.
    failed = (await client.post(f"/admin/outbox/{sync.id}/retry", headers=admin_headers)).json()
    assert failed["status"] == "pending" and failed["attempts"] == 1
    assert failed["last_error"] == SIMULATED_MESSAGE

    container.faults.crm_down = False
    retried = await client.post(f"/admin/outbox/{sync.id}/retry", headers=admin_headers)
    assert retried.status_code == 200
    assert retried.json()["status"] == "done" and retried.json()["attempts"] == 1
    assert len(crm.contacts) == 1

    again = await client.post(f"/admin/outbox/{sync.id}/retry", headers=admin_headers)
    assert again.status_code == 409


async def failed_once(chat: ChatSession, container: Container) -> OutboxItem:
    await complete_lead(chat)
    container.faults.crm_down = True
    await container.worker.drain()
    container.faults.crm_down = False
    return (await rows(container))["crm_sync"]


def hold_contact_writes(
    crm: FakeCRM, monkeypatch: pytest.MonkeyPatch
) -> tuple[asyncio.Event, asyncio.Event]:
    """Make the next contact write wait until released. Returns (entered, release)."""
    entered, release = asyncio.Event(), asyncio.Event()
    upsert = crm.upsert_contact

    async def held(contact: CRMContact) -> str:
        entered.set()
        await release.wait()
        return await upsert(contact)

    monkeypatch.setattr(crm, "upsert_contact", held)
    return entered, release


async def status_of(container: Container, item_id: uuid.UUID) -> OutboxItem:
    async with container.sessions() as session:
        row = await session.get(OutboxItem, item_id)
    assert row is not None
    return row


async def test_a_retry_waits_for_a_drain_already_writing_the_row(
    chat: ChatSession, container: Container, crm: FakeCRM, monkeypatch: pytest.MonkeyPatch
) -> None:
    sync = await failed_once(chat, container)
    entered, release = hold_contact_writes(crm, monkeypatch)
    await container.worker.retry(sync.id)
    drain = asyncio.create_task(container.worker.drain())
    await entered.wait()

    retried = asyncio.create_task(container.worker.retry_now(sync.id, wait_seconds=5))
    calls = len(crm.calls)
    release.set()
    assert (await drain).done == 1
    row = await retried
    assert row is not None and row.status == "done" and row.attempts == 1
    assert len(crm.calls) - calls == 3, "contact, deal and note once each: no second write"


async def test_a_slow_retry_keeps_running_after_the_wait(
    chat: ChatSession, container: Container, crm: FakeCRM, monkeypatch: pytest.MonkeyPatch
) -> None:
    sync = await failed_once(chat, container)
    entered, release = hold_contact_writes(crm, monkeypatch)
    row = await container.worker.retry_now(sync.id, wait_seconds=0.5)
    assert entered.is_set()
    assert row is not None and row.status == "in_flight"

    release.set()
    for _ in range(200):
        if (await status_of(container, sync.id)).status == "done":
            break
        await asyncio.sleep(0.01)
    assert (await status_of(container, sync.id)).status == "done"


async def test_shutdown_stops_a_running_retry_and_a_later_drain_finishes_it(
    chat: ChatSession,
    container: Container,
    crm: FakeCRM,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sync = await failed_once(chat, container)
    _, release = hold_contact_writes(crm, monkeypatch)
    row = await container.worker.retry_now(sync.id, wait_seconds=0.5)
    assert row is not None and row.status == "in_flight"

    await container.worker.close()
    assert (await status_of(container, sync.id)).status == "in_flight", "the lease still holds it"

    release.set()
    clock.advance(container.settings.outbox_lease_seconds + 1)
    assert (await container.worker.drain()).done == 1
    assert len(crm.contacts) == 1


async def test_a_new_detail_after_done_updates_the_same_crm_records(
    chat: ChatSession, container: Container, crm: FakeCRM
) -> None:
    await complete_lead(chat)
    await container.worker.drain()
    events = await chat.say("my name is Ayesha Malik")
    assert ChatSession.lead(events)["crm"]["status"] == "pending"
    await container.worker.drain()
    assert len(crm.contacts) == len(crm.deals) == len(crm.notes) == 1
    assert next(iter(crm.contacts.values())).lastname == "Malik"


async def test_failed_alert_is_retried_like_a_crm_write(
    chat: ChatSession, container: Container, alerts: MemorySink, clock: Clock
) -> None:
    alerts.fail = True
    await complete_lead(chat)
    await container.worker.drain()
    assert (await rows(container))["handoff_alert"].status == "pending"
    alerts.fail = False
    clock.advance(60)
    await container.worker.drain()
    assert (await rows(container))["handoff_alert"].status == "done"
