"""Finding a quoted phrase in the original message.

A field is kept only if its quote is really in the message. This is the check that
stops the model from filling a field from nothing, and the offsets it returns are
what the page underlines.
"""

from __future__ import annotations

import re


def locate(message: str, quote: str) -> tuple[int, int] | None:
    quote = quote.strip().strip("\"'")
    if not quote:
        return None
    index = message.find(quote)
    if index >= 0:
        return index, index + len(quote)
    # Same words, any case, any run of whitespace between them.
    tokens = quote.split()
    pattern = r"\s+".join(re.escape(token) for token in tokens)
    match = re.search(pattern, message, flags=re.IGNORECASE)
    if match:
        return match.start(), match.end()
    return None
