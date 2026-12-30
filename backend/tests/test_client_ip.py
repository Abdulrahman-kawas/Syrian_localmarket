"""Whose address counts (docs/CONTRACT.md section 12)."""

from __future__ import annotations

import pytest
from starlette.requests import Request

from app.core import client_ip
from app.core.config import settings


@pytest.mark.parametrize(
    ("peer", "header", "hops", "expected"),
    [
        # No proxy of ours: whatever the header says is a claim by a stranger.
        ("203.0.113.5", [], 0, "203.0.113.5"),
        ("203.0.113.5", ["1.1.1.1"], 0, "203.0.113.5"),
        # One proxy: it appended the last entry, everything before it may be invented.
        ("10.0.0.1", ["203.0.113.5"], 1, "203.0.113.5"),
        ("10.0.0.1", ["1.1.1.1, 203.0.113.5"], 1, "203.0.113.5"),
        ("10.0.0.1", ["1.1.1.1", "2.2.2.2, 203.0.113.5"], 1, "203.0.113.5"),
        # Two proxies.
        ("10.0.0.1", ["1.1.1.1, 203.0.113.5, 10.0.0.2"], 2, "203.0.113.5"),
        # Fewer entries than proxies: it came another way, so believe only the socket.
        ("10.0.0.1", [], 1, "10.0.0.1"),
        ("10.0.0.1", ["1.1.1.1"], 2, "10.0.0.1"),
        # Ports, IPv6 and rubbish.
        ("10.0.0.1", ["203.0.113.5:4711"], 1, "203.0.113.5"),
        ("10.0.0.1", ["[2001:db8::7]:4711"], 1, "2001:db8::7"),
        ("::ffff:203.0.113.5", [], 0, "203.0.113.5"),
        ("10.0.0.1", ["unknown"], 1, "10.0.0.1"),
        ("testclient", [], 0, None),
        (None, [], 0, None),
    ],
)
def test_who_is_calling(peer, header, hops, expected) -> None:
    found = client_ip.resolve(peer, header, hops)
    assert (str(found) if found else None) == expected


def _request(peer: str) -> Request:
    return Request({"type": "http", "headers": [], "client": (peer, 1)})


def test_an_ipv6_subscriber_is_one_caller(monkeypatch) -> None:
    monkeypatch.setattr(settings, "trusted_proxy_hops", 0)
    first, second, other = (
        client_ip.limiter_identity(_request(peer))
        for peer in ("2001:db8:1:2::1", "2001:db8:1:2:ffff::9", "2001:db8:1:3::1")
    )
    assert first == second == "2001:db8:1:2::/64"
    assert other != first


def test_default_number_of_proxies(monkeypatch) -> None:
    monkeypatch.setattr(settings, "trusted_proxy_hops", None)
    assert settings.proxy_hops == 0
    monkeypatch.setattr(settings, "app_env", "production")
    assert settings.proxy_hops == 1
