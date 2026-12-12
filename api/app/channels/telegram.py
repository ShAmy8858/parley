"""The Telegram channel: the same engine, reached through a bot webhook."""

from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.channels.telegram_client import TelegramBot, TelegramError
from app.container import Container
from app.core.deps import get_container
from app.core.errors import AppError
from app.dialogue.engine import DoneEvent, DuplicateMessage, InboundMessage
from app.domain.lead import Field as LeadField

log = logging.getLogger(__name__)
router = APIRouter(tags=["telegram"])

MAX_TEXT = 1000
NOT_TEXT = "I can only read text messages here. Please type your answer."
TOO_FAST = "You're sending messages quickly. Give it a minute and try again."


class TgUser(BaseModel):
    id: int


class TgChat(BaseModel):
    id: int
    type: str


class TgContact(BaseModel):
    phone_number: str
    user_id: int | None = None


class TgMessage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message_id: int
    chat: TgChat
    sender: TgUser | None = Field(default=None, alias="from")
    text: str | None = None
    contact: TgContact | None = None


class TgUpdate(BaseModel):
    update_id: int
    message: TgMessage | None = None


async def process_update(container: Container, client: TelegramBot, update: TgUpdate) -> None:
    message = update.message
    if message is None:
        return
    chat_id = str(message.chat.id)
    try:
        limit = await container.limiter.hit(
            f"tg:{chat_id}:min", container.settings.rate_limit_per_minute, 60
        )
        if not limit.allowed:
            await client.send_message(chat_id, TOO_FAST)
            return

        text = (message.text or "").strip()
        if text.startswith("/start"):
            _, opening = await container.dialogue.start(
                InboundMessage(channel="telegram", text="", external_conversation_id=chat_id)
            )
            await client.send_message(chat_id, opening)
            return

        contact_phone = None
        if message.contact and message.sender and message.contact.user_id == message.sender.id:
            contact_phone = message.contact.phone_number
            text = contact_phone
        if not text:
            await client.send_message(chat_id, NOT_TEXT)
            return

        inbound = InboundMessage(
            channel="telegram",
            text=text[:MAX_TEXT],
            external_conversation_id=chat_id,
            external_message_id=str(update.update_id),
            contact_phone=contact_phone,
        )
        await client.typing(chat_id)
        done: DoneEvent | None = None
        async for event in container.dialogue.handle(inbound):
            if isinstance(event, DoneEvent):
                done = event
        if done is not None:
            await client.send_message(
                chat_id, done.reply, ask_phone=done.awaiting == LeadField.PHONE.value
            )
    except DuplicateMessage:
        log.info("telegram_duplicate_update", extra={"update_id": update.update_id})
    except TelegramError as error:
        log.warning("telegram_send_failed", extra={"error": str(error)})
    except Exception:  # background task: nobody else will log it
        log.exception("telegram_update_failed", extra={"update_id": update.update_id})


@router.post("/telegram/webhook", status_code=200)
async def telegram_webhook(
    request: Request,
    background: BackgroundTasks,
    container: Container = Depends(get_container),
) -> dict[str, bool]:
    settings = container.settings
    if container.telegram is None or settings.telegram_webhook_secret is None:
        raise AppError(404, "not_found", "Telegram is not configured.")
    given = request.headers.get("x-telegram-bot-api-secret-token", "")
    expected = settings.telegram_webhook_secret.get_secret_value()
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise AppError(401, "unauthorized", "Bad webhook secret.")
    try:
        update = TgUpdate.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise AppError(400, "bad_request", "Not a Telegram update.") from error
    if update.message is not None and update.message.chat.type == "private":
        if settings.serverless:
            # Nothing runs after the response there, so answer before returning.
            await process_update(container, container.telegram, update)
            await container.finish_queued_work()
        else:
            background.add_task(process_update, container, container.telegram, update)
    return {"ok": True}
