"""Conversation tokens: proof that the caller started this conversation.

A conversation id alone is not enough to read it, because the record holds a phone number.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import uuid


class ConversationTokens:
    def __init__(self, secret: str) -> None:
        self._key = secret.encode()

    def sign(self, conversation_id: uuid.UUID) -> str:
        digest = hmac.new(
            self._key, b"conversation:" + conversation_id.bytes, hashlib.sha256
        ).digest()
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")

    def verify(self, conversation_id: uuid.UUID, token: str | None) -> bool:
        if not token:
            return False
        return hmac.compare_digest(self.sign(conversation_id), token)
