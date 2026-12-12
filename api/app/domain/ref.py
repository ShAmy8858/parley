from __future__ import annotations

import uuid


def conversation_ref(conversation_id: uuid.UUID) -> str:
    """A short reference a salesperson can read aloud: P-7F3A2C.

    Taken from the random tail of the UUIDv7, not the timestamp head, so two
    conversations started in the same second get different refs.
    """
    return f"P-{conversation_id.hex[-6:].upper()}"
