"""Builds the application's parts once. Tests pass fakes for the outside systems."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from app.alerts.sinks import AlertSink, build_sink
from app.channels.telegram_client import TelegramBot, TelegramClient
from app.core.config import Settings
from app.core.ratelimit import MemoryRateLimiter, RateLimiter, UpstashRateLimiter
from app.core.tokens import ConversationTokens
from app.crm.base import CRMClient
from app.crm.fake import FakeCRM
from app.crm.faulty import FaultSwitch, FaultyCRM
from app.crm.hubspot import HubSpotClient
from app.db.models import utcnow
from app.db.session import SessionFactory, build_engine, build_session_factory
from app.dialogue.engine import Engine, LLMBudget
from app.dialogue.writer import ReplyWriter
from app.extraction.hybrid import HybridExtractor
from app.extraction.llm import LLMExtractor
from app.extraction.rules import RuleExtractor
from app.llm.base import LLMProvider
from app.llm.factory import build_llm
from app.outbox.worker import OutboxWorker


class _BuildFromSettings:
    """Default for `llm`: build the provider chain from settings. Pass None for rules only."""


FROM_SETTINGS = _BuildFromSettings()

log = logging.getLogger(__name__)


@dataclass
class Container:
    settings: Settings
    db: AsyncEngine
    sessions: SessionFactory
    http: httpx.AsyncClient
    tokens: ConversationTokens
    limiter: RateLimiter
    faults: FaultSwitch
    crm: CRMClient
    alerts: AlertSink
    llm_name: str
    worker: OutboxWorker
    dialogue: Engine
    telegram: TelegramBot | None

    @property
    def runs_worker(self) -> bool:
        return self.settings.run_worker and not self.settings.serverless

    async def finish_queued_work(self) -> None:
        """On a serverless host, write what this request queued while it is still open.

        Elsewhere the background worker does it. A failure here is logged, not raised: the
        visitor already has the reply, the row stays queued, and the cron retries it.
        """
        if not self.settings.serverless:
            return
        try:
            await self.worker.drain()
        except Exception:
            log.exception("outbox_inline_drain_failed")

    async def close(self) -> None:
        await self.http.aclose()
        await self.db.dispose()


def _build_crm(settings: Settings, http: httpx.AsyncClient) -> CRMClient:
    if settings.hubspot_token:
        return HubSpotClient(
            settings.hubspot_token.get_secret_value(),
            http,
            pipeline=settings.hubspot_pipeline,
            stages={
                "hot": settings.hubspot_stage_hot,
                "warm": settings.hubspot_stage_warm,
                "cold": settings.hubspot_stage_cold,
            },
            timeout_seconds=settings.hubspot_timeout_seconds,
        )
    return FakeCRM()


def build_container(
    settings: Settings,
    *,
    http: httpx.AsyncClient | None = None,
    crm: CRMClient | None = None,
    alerts: AlertSink | None = None,
    llm: LLMProvider | _BuildFromSettings | None = FROM_SETTINGS,
    limiter: RateLimiter | None = None,
    clock: Callable[[], datetime] = utcnow,
) -> Container:
    http = http or httpx.AsyncClient(follow_redirects=False)
    db = build_engine(settings)
    sessions = build_session_factory(db)
    faults = FaultSwitch()
    crm_client = FaultyCRM(crm or _build_crm(settings, http), faults)
    webhook = settings.alert_webhook_url.get_secret_value() if settings.alert_webhook_url else None
    alert_sink = alerts or build_sink(webhook, http)

    if limiter is None:
        memory = MemoryRateLimiter()
        if settings.upstash_redis_rest_url and settings.upstash_redis_rest_token:
            limiter = UpstashRateLimiter(
                settings.upstash_redis_rest_url,
                settings.upstash_redis_rest_token.get_secret_value(),
                http,
                memory,
            )
        else:
            limiter = memory

    model: LLMProvider | None = build_llm(settings) if isinstance(llm, _BuildFromSettings) else llm
    extractor = HybridExtractor(RuleExtractor(), LLMExtractor(model) if model else None)
    writer = ReplyWriter(model)
    admin_url = f"{settings.public_web_url.rstrip('/')}/admin"

    worker = OutboxWorker(
        sessions,
        crm_client,
        alert_sink,
        base_delay_seconds=settings.outbox_base_delay_seconds,
        poll_seconds=settings.outbox_poll_seconds,
        lease_seconds=settings.outbox_lease_seconds,
        admin_url=admin_url,
        clock=clock,
    )
    dialogue = Engine(
        sessions,
        extractor,
        writer,
        LLMBudget(limiter, settings.llm_daily_call_limit),
        crm_provider=crm_client.provider,
        crm_label=crm_client.label,
        max_attempts=settings.outbox_max_attempts,
        admin_url=admin_url,
        on_outbox=worker.kick,
        clock=clock,
    )
    telegram = None
    if settings.telegram_bot_token:
        telegram = TelegramClient(settings.telegram_bot_token.get_secret_value(), http)

    return Container(
        settings=settings,
        db=db,
        sessions=sessions,
        http=http,
        tokens=ConversationTokens(settings.conversation_secret.get_secret_value()),
        limiter=limiter,
        faults=faults,
        crm=crm_client,
        alerts=alert_sink,
        llm_name=model.name if model else "rules",
        worker=worker,
        dialogue=dialogue,
        telegram=telegram,
    )
