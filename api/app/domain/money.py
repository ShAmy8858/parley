"""Formatting rupee amounts. Amounts are whole rupees stored as integers."""

from __future__ import annotations


def format_pkr(amount: int) -> str:
    return f"PKR {amount:,}"


def format_pkr_short(amount: int) -> str:
    """PKR 980,000 -> PKR 0.98 million; used where a rough figure reads better."""
    if amount >= 100_000:
        return f"PKR {amount / 1_000_000:.2f} million"
    return format_pkr(amount)
