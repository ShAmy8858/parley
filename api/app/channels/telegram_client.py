"""The few Telegram Bot API calls Parley needs."""

from __future__ import annotations

import logging
from typing import Any, Protocol

import httpx

log = logging.getLogger(__name__)

SHARE_PHONE_LABEL = "Share my number"


class TelegramError(Exception):
    pass


class TelegramBot(Protocol):
    """What the channel needs from Telegram; tests pass a fake."""

    async def send_message(self, chat_id: str, text: str, *, ask_phone: bool = False) -> None: ...

    async def typing(self, chat_id: str) -> None: ...

    async def set_webhook(self, url: str, secret: str) -> None: ...


class TelegramClient:
    def __init__(self, token: str, http: httpx.AsyncClient) -> None:
        self._base = f"https://api.telegram.org/bot{token}"
        self._http = http

    async def _call(self, method: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self._http.post(f"{self._base}/{method}", json=body, timeout=10.0)
        except httpx.HTTPError as error:
            # The URL holds the bot token: report the method, never the URL.
            raise TelegramError(f"Telegram {method} failed ({type(error).__name__})") from None
        data: dict[str, Any] = response.json() if response.content else {}
        if response.status_code >= 400 or not data.get("ok"):
            raise TelegramError(f"Telegram {method} returned {response.status_code}")
        return data

    async def send_message(self, chat_id: str, text: str, *, ask_phone: bool = False) -> None:
        markup: dict[str, Any] = (
            {
                "keyboard": [[{"text": SHARE_PHONE_LABEL, "request_contact": True}]],
                "one_time_keyboard": True,
                "resize_keyboard": True,
            }
            if ask_phone
            else {"remove_keyboard": True}
        )
        await self._call("sendMessage", {"chat_id": chat_id, "text": text, "reply_markup": markup})

    async def typing(self, chat_id: str) -> None:
        try:
            await self._call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
        except TelegramError:
            log.info("telegram_typing_failed")

    async def set_webhook(self, url: str, secret: str) -> None:
        await self._call(
            "setWebhook",
            {
                "url": url,
                "secret_token": secret,
                "allowed_updates": ["message"],
                "drop_pending_updates": True,
            },
        )
