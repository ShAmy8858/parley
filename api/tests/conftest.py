from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.alerts.sinks import MemorySink
from app.container import Container, build_container
from app.core.config import Settings
from app.core.ratelimit import MemoryRateLimiter
from app.crm.fake import FakeCRM
from app.db.models import Base
from app.llm.base import LLMProvider
from app.main import create_app

ADMIN_TOKEN = "admin-token-for-tests-0123456789"


class Clock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    return Settings(
        environment="test",
        database_url=url,
        conversation_secret=SecretStr("conversation-secret-for-tests-0123456789"),
        admin_token=SecretStr(ADMIN_TOKEN),
        run_worker=False,
        outbox_max_attempts=3,
        outbox_base_delay_seconds=10,
        rate_limit_per_minute=100,
        rate_limit_per_day=1000,
        public_web_url="https://parley.test",
        # Ignore any local .env. pydantic-settings accepts _env_file at runtime; its
        # generated __init__ signature does not list it.
        _env_file=None,  # type: ignore[call-arg]
    )


@pytest.fixture
def crm() -> FakeCRM:
    return FakeCRM()


@pytest.fixture
def alerts() -> MemorySink:
    return MemorySink()


@pytest.fixture
def make_container(
    settings: Settings, crm: FakeCRM, alerts: MemorySink, clock: Clock
) -> Callable[..., Container]:
    def _make(llm: LLMProvider | None = None, **overrides: Any) -> Container:
        return build_container(
            settings,
            crm=overrides.get("crm", crm),
            alerts=alerts,
            llm=llm,
            # Rate-limit windows follow the test clock, so no test straddles a real minute.
            limiter=overrides.get(
                "limiter", MemoryRateLimiter(clock=lambda: clock.now.timestamp())
            ),
            clock=clock,
        )

    return _make


async def _reset_schema(container: Container) -> None:
    async with container.db.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)


@pytest.fixture
async def container(make_container: Callable[..., Container]) -> AsyncIterator[Container]:
    built = make_container()
    await _reset_schema(built)
    yield built
    await built.close()


@pytest.fixture
async def client(container: Container, settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings, container_factory=lambda _: container)
    app.state.container = container
    transport = httpx.ASGITransport(app=app, client=("203.0.113.7", 50000))
    async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as http:
        yield http


def parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        name, data = "", ""
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line.removeprefix("event: ")
            elif line.startswith("data: "):
                data = line.removeprefix("data: ")
        if name:
            events.append((name, json.loads(data)))
    return events


class ChatSession:
    """Drives POST /chat the way the browser does: keeps the id and token between turns."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.conversation_id: str | None = None
        self.token: str | None = None

    async def say(self, message: str) -> list[tuple[str, dict[str, Any]]]:
        body: dict[str, Any] = {"message": message}
        headers = {}
        if self.conversation_id:
            body["conversation_id"] = self.conversation_id
            headers["X-Conversation-Token"] = self.token or ""
        response = await self.client.post("/chat", json=body, headers=headers)
        assert response.status_code == 200, response.text
        events = parse_sse(response.text)
        meta = next(data for name, data in events if name == "meta")
        self.conversation_id = meta["conversation_id"]
        self.token = meta["token"]
        return events

    @staticmethod
    def reply(events: list[tuple[str, dict[str, Any]]]) -> str:
        return next(data["reply"] for name, data in events if name == "done")

    @staticmethod
    def lead(events: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
        return next(data["lead"] for name, data in events if name == "done")


@pytest.fixture
def chat(client: httpx.AsyncClient) -> ChatSession:
    return ChatSession(client)


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {ADMIN_TOKEN}"}
