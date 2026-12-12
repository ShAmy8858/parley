"""On a serverless host (Vercel) nothing runs between requests, so the chat turn that queues
CRM work finishes it before its response ends."""

from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.container import Container
from app.crm.fake import FakeCRM
from app.db.models import OutboxItem
from tests.conftest import ChatSession
from tests.fakes import FakeTelegram
from tests.integration.test_chat_api import DEMO


@pytest.fixture
def serverless(container: Container) -> Container:
    container.settings.serverless = True
    return container


async def outbox(container: Container) -> dict[str, OutboxItem]:
    async with container.sessions() as session:
        rows = (await session.scalars(select(OutboxItem))).all()
    return {row.kind: row for row in rows}


async def test_the_confirming_turn_writes_the_crm_before_it_ends(
    serverless: Container, chat: ChatSession, client: httpx.AsyncClient, crm: FakeCRM
) -> None:
    events: list[tuple[str, dict[str, Any]]] = []
    for message in DEMO:
        events = await chat.say(message)
    assert ChatSession.lead(events)["crm"]["status"] == "pending", "done goes out first"

    rows = await outbox(serverless)
    assert {kind: row.status for kind, row in rows.items()} == {
        "crm_sync": "done",
        "handoff_alert": "done",
    }
    assert len(crm.contacts) == len(crm.deals) == len(crm.notes) == 1

    lead = (
        await client.get(
            f"/conversations/{chat.conversation_id}/lead",
            headers={"X-Conversation-Token": chat.token or ""},
        )
    ).json()
    assert lead["crm"]["status"] == "written"


async def test_a_crm_outage_leaves_the_reply_whole_and_the_write_queued(
    serverless: Container, chat: ChatSession
) -> None:
    serverless.faults.crm_down = True
    events: list[tuple[str, dict[str, Any]]] = []
    for message in DEMO:
        events = await chat.say(message)

    names = [name for name, _ in events]
    assert names[-1] == "done" and "error" not in names
    rows = await outbox(serverless)
    assert rows["crm_sync"].status == "pending"
    assert rows["crm_sync"].attempts == 1
    assert rows["crm_sync"].last_error
    assert rows["handoff_alert"].status == "done"


async def test_without_serverless_the_turn_leaves_the_write_to_the_worker(
    container: Container, chat: ChatSession, crm: FakeCRM
) -> None:
    for message in DEMO:
        await chat.say(message)
    rows = await outbox(container)
    assert {row.status for row in rows.values()} == {"pending"}
    assert crm.contacts == {}


def test_no_background_worker_on_a_serverless_host(serverless: Container) -> None:
    assert serverless.settings.run_worker is False  # the test settings
    serverless.settings.run_worker = True
    assert serverless.runs_worker is False
    serverless.settings.serverless = False
    assert serverless.runs_worker is True


async def test_telegram_answers_before_the_webhook_returns(
    serverless: Container, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    serverless.settings.telegram_bot_token = SecretStr("123:abc")
    serverless.settings.telegram_webhook_secret = SecretStr("webhook-secret")
    bot = FakeTelegram()
    serverless.telegram = bot
    finished: list[bool] = []
    original = serverless.finish_queued_work

    async def spy() -> None:
        finished.append(True)
        await original()

    monkeypatch.setattr(serverless, "finish_queued_work", spy)
    body: dict[str, Any] = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "chat": {"id": 555, "type": "private"},
            "from": {"id": 555},
            "text": "/start",
        },
    }
    headers = {"X-Telegram-Bot-Api-Secret-Token": "webhook-secret"}
    response = await client.post("/telegram/webhook", json=body, headers=headers)
    assert response.status_code == 200
    assert bot.sent and bot.sent[-1][1].startswith("Salaam.")
    assert finished == [True]
