"""The web channel: POST /chat streams a turn as server-sent events."""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.container import Container
from app.core.deps import client_ip, enforce_rate_limit, get_container
from app.core.errors import AppError
from app.dialogue.engine import (
    ConversationNotFound,
    DoneEvent,
    EngineEvent,
    InboundMessage,
    LeadEvent,
    MetaEvent,
    NoticeEvent,
    ReplaceEvent,
    TokenEvent,
)
from app.dialogue.views import ConversationView, LeadView, load_messages

log = logging.getLogger(__name__)
router = APIRouter(tags=["web"])

MAX_MESSAGE_CHARS = 1000
TokenHeader = Annotated[str | None, Header(alias="X-Conversation-Token")]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: uuid.UUID | None = None
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)

    @field_validator("message")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message is empty")
        return stripped


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


def _encode(event: EngineEvent, container: Container) -> str:
    match event:
        case MetaEvent():
            return sse(
                "meta",
                {
                    "conversation_id": str(event.conversation_id),
                    "token": container.tokens.sign(event.conversation_id),
                    "visitor_message_id": str(event.visitor_message_id),
                    "created": event.created,
                    "greeting": event.greeting,
                },
            )
        case LeadEvent():
            return sse(
                "lead",
                {"lead": event.lead.model_dump(mode="json"), "new_fields": list(event.new_fields)},
            )
        case TokenEvent():
            return sse("token", {"text": event.text})
        case ReplaceEvent():
            return sse("replace", {"text": event.text})
        case NoticeEvent():
            return sse("notice", {"code": event.code, "message": event.message})
        case DoneEvent():
            return sse(
                "done",
                {
                    "agent_message_id": str(event.agent_message_id),
                    "phase": event.phase,
                    "reply": event.reply,
                    "lead": event.lead.model_dump(mode="json"),
                },
            )


def _check_token(container: Container, conversation_id: uuid.UUID, token: str | None) -> None:
    if not container.tokens.verify(conversation_id, token):
        raise AppError(403, "forbidden", "This conversation belongs to another session.")


@router.post(
    "/chat",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Server-sent events"}},
)
async def chat(
    body: ChatRequest,
    request: Request,
    token: TokenHeader = None,
    container: Container = Depends(get_container),
) -> StreamingResponse:
    await enforce_rate_limit(
        container, f"chat:{client_ip(request, container.settings.trusted_proxy_hops)}"
    )
    if body.conversation_id is not None:
        _check_token(container, body.conversation_id, token)

    events = container.dialogue.handle(
        InboundMessage(channel="web", text=body.message, conversation_id=body.conversation_id)
    )
    try:
        first = await anext(events)
    except ConversationNotFound as error:
        raise AppError(
            404, "not_found", "That conversation has ended or expired. Start a new one."
        ) from error

    async def stream() -> AsyncIterator[str]:
        yield _encode(first, container)
        try:
            async for event in events:
                yield _encode(event, container)
        except Exception:  # the stream has started; the client needs an event, not a 500
            log.exception("chat_stream_failed")
            yield sse(
                "error",
                {
                    "code": "internal_error",
                    "message": "The reply failed part way. Send your message again.",
                },
            )
        # After the last event, so the visitor is not kept waiting; the page polls the
        # record for the CRM result.
        await container.finish_queued_work()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationView)
async def get_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    token: TokenHeader = None,
    container: Container = Depends(get_container),
) -> ConversationView:
    _check_token(container, conversation_id, token)
    async with container.sessions() as session:
        lead = await container.dialogue.lead_view(session, conversation_id)
        if lead is None:
            raise AppError(404, "not_found", "That conversation has ended or expired.")
        messages = await load_messages(session, conversation_id)
    return ConversationView(conversation_id=conversation_id, messages=messages, lead=lead)


@router.get("/conversations/{conversation_id}/lead", response_model=LeadView)
async def get_lead(
    conversation_id: uuid.UUID,
    request: Request,
    token: TokenHeader = None,
    container: Container = Depends(get_container),
) -> LeadView:
    _check_token(container, conversation_id, token)
    ip = client_ip(request, container.settings.trusted_proxy_hops)
    poll = await container.limiter.hit(f"poll:{ip}", 120, 60)
    if not poll.allowed:
        raise AppError(429, "rate_limited", "Too many record checks. Wait a moment.")
    async with container.sessions() as session:
        lead = await container.dialogue.lead_view(session, conversation_id)
    if lead is None:
        raise AppError(404, "not_found", "That conversation has ended or expired.")
    return lead
