"""Where alerts go: a Slack or Discord incoming webhook, or the log when neither is set."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Alert:
    title: str
    lines: tuple[str, ...]
    link: str | None = None


class AlertError(Exception):
    pass


class AlertSink(Protocol):
    name: str

    async def send(self, alert: Alert) -> None: ...


def _slack_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class SlackSink:
    name = "slack"

    def __init__(self, url: str, http: httpx.AsyncClient) -> None:
        self._url = url
        self._http = http

    async def send(self, alert: Alert) -> None:
        lines = [f"*{_slack_escape(alert.title)}*", *(_slack_escape(line) for line in alert.lines)]
        if alert.link:
            lines.append(f"<{alert.link}|Open the owner view>")
        await _post(self._http, self._url, {"text": "\n".join(lines)})


class DiscordSink:
    name = "discord"

    def __init__(self, url: str, http: httpx.AsyncClient) -> None:
        self._url = url
        self._http = http

    async def send(self, alert: Alert) -> None:
        lines = [f"**{alert.title}**", *alert.lines]
        if alert.link:
            lines.append(alert.link)
        content = "\n".join(lines)[:1900]
        # Visitor text is in the alert: never let it ping anyone.
        await _post(self._http, self._url, {"content": content, "allowed_mentions": {"parse": []}})


class LogSink:
    name = "log"

    async def send(self, alert: Alert) -> None:
        log.warning("alert", extra={"title": alert.title, "lines": list(alert.lines)})


@dataclass
class MemorySink:
    """For tests."""

    name: str = "memory"
    fail: bool = False

    def __post_init__(self) -> None:
        self.sent: list[Alert] = []

    async def send(self, alert: Alert) -> None:
        if self.fail:
            raise AlertError("memory sink set to fail")
        self.sent.append(alert)


async def _post(http: httpx.AsyncClient, url: str, body: dict[str, object]) -> None:
    try:
        response = await http.post(url, json=body, timeout=8.0)
    except httpx.HTTPError as error:
        raise AlertError(f"Could not reach the alert webhook ({type(error).__name__})") from error
    if response.status_code >= 400:
        raise AlertError(f"Alert webhook returned {response.status_code}")


def build_sink(webhook_url: str | None, http: httpx.AsyncClient) -> AlertSink:
    if not webhook_url:
        return LogSink()
    if "hooks.slack.com" in webhook_url:
        return SlackSink(webhook_url, http)
    return DiscordSink(webhook_url, http)
