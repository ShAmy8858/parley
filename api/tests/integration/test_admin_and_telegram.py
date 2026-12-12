import logging
from datetime import timedelta

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import func, select, update

from app.channels.telegram import TgUpdate, process_update
from app.container import Container
from app.db.models import Conversation, Message, OutboxItem
from tests.conftest import ChatSession, Clock
from tests.fakes import FakeTelegram


async def test_admin_routes_need_the_token(client: httpx.AsyncClient) -> None:
    for method, path in [
        ("GET", "/admin/summary"),
        ("GET", "/admin/outbox"),
        ("POST", "/admin/outbox/drain"),
        ("GET", "/admin/handoffs"),
        ("GET", "/admin/leads"),
        ("POST", "/admin/faults/crm"),
    ]:
        for headers in ({}, {"Authorization": "Bearer wrong-token-wrong-token"}):
            response = await client.request(method, path, headers=headers, json={"enabled": True})
            assert response.status_code == 401, (method, path)


async def test_summary_counts(
    chat: ChatSession, client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    for message in [
        "bill 45k, apna ghar hai Islamabad mein",
        "ghar",
        "is mahine",
        "Ayesha",
        "0300 1234567",
        "yes",
    ]:
        await chat.say(message)
    summary = (await client.get("/admin/summary", headers=admin_headers)).json()
    assert summary["conversations"] == 1
    assert summary["confirmed"] == 1
    assert summary["tiers"] == {"hot": 1, "warm": 0, "cold": 0}
    assert summary["handoffs"] == 1
    assert summary["outbox"]["pending"] == 2
    assert summary["crm_label"] == "Demo CRM (in memory)"
    assert len(summary["daily"]) == 7
    assert summary["daily"][-1]["conversations"] == 1 and summary["daily"][-1]["hot"] == 1
    assert sum(day["conversations"] for day in summary["daily"][:-1]) == 0

    leads = (await client.get("/admin/leads", headers=admin_headers)).json()
    assert leads[0]["phone"] == "0300 1234567" and leads[0]["tier"] == "hot"
    handoffs = (await client.get("/admin/handoffs", headers=admin_headers)).json()
    assert handoffs[0]["reason"] == "hot_lead"


async def test_fault_switch(
    client: httpx.AsyncClient,
    container: Container,
    admin_headers: dict[str, str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="app.audit"):
        response = await client.post(
            "/admin/faults/crm", json={"enabled": True}, headers=admin_headers
        )
    audit = [record for record in caplog.records if record.name == "app.audit"]
    assert [(record.getMessage(), vars(record).get("crm_down")) for record in audit] == [
        ("owner_fault_switch", True)
    ]
    assert response.json() == {"crm_down": True}
    assert container.faults.crm_down
    await client.post("/admin/faults/crm", json={"enabled": False}, headers=admin_headers)
    assert not container.faults.crm_down


async def test_outbox_pagination(
    client: httpx.AsyncClient, container: Container, admin_headers: dict[str, str]
) -> None:
    for index in range(3):
        session = ChatSession(client)
        for message in [
            f"bill 4{index}k",
            "own",
            "house",
            "Islamabad",
            "later",
            "Sara",
            f"0300 123456{index}",
            "yes",
        ]:
            await session.say(message)
    first = (await client.get("/admin/outbox?limit=2", headers=admin_headers)).json()
    assert len(first["items"]) == 2 and first["next_cursor"]
    second = (
        await client.get(
            f"/admin/outbox?limit=2&cursor={first['next_cursor']}", headers=admin_headers
        )
    ).json()
    seen = {item["id"] for item in first["items"]} | {item["id"] for item in second["items"]}
    assert len(seen) == len(first["items"]) + len(second["items"])
    bad = await client.get("/admin/outbox?cursor=nonsense", headers=admin_headers)
    assert bad.status_code == 400


async def test_purge_keeps_conversations_with_undelivered_writes(
    chat: ChatSession, client: httpx.AsyncClient, container: Container, clock: Clock
) -> None:
    for message in [
        "bill 45k, apna ghar hai Islamabad mein",
        "ghar",
        "is mahine",
        "Ayesha",
        "0300 1234567",
        "yes",
    ]:
        await chat.say(message)
    other = ChatSession(client)
    await other.say("just looking")

    async with container.sessions.begin() as session:
        await session.execute(
            update(Conversation).values(updated_at=clock.now - timedelta(days=40))
        )
    purged = await container.worker.purge(retention_days=30)
    assert purged == 1, "only the conversation without pending writes goes"

    await container.worker.drain()
    async with container.sessions.begin() as session:
        await session.execute(
            update(Conversation).values(updated_at=clock.now - timedelta(days=40))
        )
    assert await container.worker.purge(retention_days=30) == 1
    async with container.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(OutboxItem)) == 0


@pytest.fixture
def telegram_settings(container: Container) -> FakeTelegram:
    container.settings.telegram_bot_token = SecretStr("123:abc")
    container.settings.telegram_webhook_secret = SecretStr("webhook-secret")
    return FakeTelegram()


def update_for(update_id: int, text: str | None = None, contact: str | None = None) -> TgUpdate:
    message: dict[str, object] = {
        "message_id": update_id,
        "chat": {"id": 555, "type": "private"},
        "from": {"id": 555},
    }
    if text is not None:
        message["text"] = text
    if contact is not None:
        message["contact"] = {"phone_number": contact, "user_id": 555}
    return TgUpdate.model_validate({"update_id": update_id, "message": message})


async def test_telegram_runs_the_same_engine(
    container: Container, telegram_settings: FakeTelegram
) -> None:
    bot = telegram_settings
    await process_update(container, bot, update_for(1, "/start"))
    assert bot.sent[-1][1].startswith("Salaam.")

    for update_id, text in enumerate(
        ["bijli ka bill 45 hazar", "apni chhat", "ghar", "Islamabad", "is mahine", "Ayesha"],
        start=2,
    ):
        await process_update(container, bot, update_for(update_id, text))
    assert bot.sent[-1][2] is True, "asking for the phone shows Telegram's share-number button"

    await process_update(container, bot, update_for(20, contact="+92 300 1234567"))
    assert "Kya yeh sahi hai?" in bot.sent[-1][1], "the conversation stays in Roman Urdu"
    assert "0300 1234567" in bot.sent[-1][1]


async def test_telegram_retries_do_not_double_count(
    container: Container, telegram_settings: FakeTelegram
) -> None:
    bot = telegram_settings
    await process_update(container, bot, update_for(7, "bill 30k"))
    await process_update(container, bot, update_for(7, "bill 30k"))
    assert len(bot.sent) == 1
    async with container.sessions() as session:
        visitor = await session.scalar(
            select(func.count()).select_from(Message).where(Message.role == "visitor")
        )
    assert visitor == 1


async def test_telegram_webhook_checks_the_secret(
    client: httpx.AsyncClient, container: Container, telegram_settings: FakeTelegram
) -> None:
    container.telegram = telegram_settings
    body = {
        "update_id": 1,
        "message": {"message_id": 1, "chat": {"id": 1, "type": "private"}, "text": "hi"},
    }
    assert (await client.post("/telegram/webhook", json=body)).status_code == 401
    wrong = {"X-Telegram-Bot-Api-Secret-Token": "nope"}
    assert (await client.post("/telegram/webhook", json=body, headers=wrong)).status_code == 401
    right = {"X-Telegram-Bot-Api-Secret-Token": "webhook-secret"}
    response = await client.post("/telegram/webhook", json=body, headers=right)
    assert response.status_code == 200 and response.json() == {"ok": True}


async def test_telegram_is_404_when_not_configured(client: httpx.AsyncClient) -> None:
    response = await client.post("/telegram/webhook", json={"update_id": 1})
    assert response.status_code == 404


async def test_client_ip_check_shows_what_the_api_sees(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get(
        "/admin/client-ip", headers={**admin_headers, "X-Forwarded-For": "1.1.1.1, 203.0.113.7"}
    )
    body = response.json()
    assert body["forwarded_for"] == ["1.1.1.1", "203.0.113.7"]
    assert body["trusted_proxy_hops"] == 0
    assert body["resolved"] == body["socket_peer"]
    assert (await client.get("/admin/client-ip")).status_code == 401
