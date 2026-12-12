"""The rate-limit key must not be something the client can choose."""

import pytest
from starlette.requests import Request

from app.core.deps import client_ip


def _request(forwarded: str | None, peer: str = "10.0.0.9") -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 5000)})


def test_without_trusted_proxies_the_header_is_ignored() -> None:
    assert client_ip(_request("203.0.113.7"), 0) == "10.0.0.9"


@pytest.mark.parametrize(
    ("header", "hops", "expected"),
    [
        ("203.0.113.7", 1, "203.0.113.7"),
        # A client that sends its own header only adds entries on the left.
        ("1.1.1.1, 203.0.113.7", 1, "203.0.113.7"),
        ("1.1.1.1, 2.2.2.2, 203.0.113.7, 172.16.0.1", 2, "203.0.113.7"),
        # Fewer entries than proxies: the leftmost is the best there is.
        ("203.0.113.7", 2, "203.0.113.7"),
        (" , 203.0.113.7 ,", 1, "203.0.113.7"),
    ],
)
def test_counts_trusted_hops_from_the_right(header: str, hops: int, expected: str) -> None:
    assert client_ip(_request(header), hops) == expected


def test_an_empty_header_falls_back_to_the_peer() -> None:
    assert client_ip(_request(""), 1) == "10.0.0.9"
    assert client_ip(_request(None), 1) == "10.0.0.9"
