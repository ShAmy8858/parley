"""Retry timing for outbox rows. Pure, so the schedule is testable."""

from __future__ import annotations

import random

MAX_DELAY_SECONDS = 6 * 60 * 60
GROWTH = 4
JITTER = 0.2


def retry_delay(failures: int, base_seconds: float, rng: random.Random) -> float:
    """Seconds to wait after the given number of failed attempts (1 or more).

    With a 10 s base: about 10 s, 40 s, 160 s, 640 s, then capped at six hours,
    each spread by up to 20% so a CRM outage does not end in a stampede.
    """
    if failures < 1:
        raise ValueError("failures must be at least 1")
    raw = base_seconds * GROWTH ** (failures - 1)
    capped = min(raw, MAX_DELAY_SECONDS)
    return capped * rng.uniform(1 - JITTER, 1 + JITTER)
