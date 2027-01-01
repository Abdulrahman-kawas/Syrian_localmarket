"""Work out who is really calling when proxies sit in front of the API.

``X-Forwarded-For`` is a list anybody can start; only the entries added by our own
proxies are trustworthy, and those are the last ones. With N trusted proxies the caller
is therefore the N-th entry from the right, never the first.
"""

from __future__ import annotations

import ipaddress

from starlette.requests import HTTPConnection

from app.core.config import settings

_Address = ipaddress.IPv4Address | ipaddress.IPv6Address


def _parse(value: str) -> _Address | None:
    """Parse ``1.2.3.4``, ``1.2.3.4:567``, ``::1`` or ``[::1]:567``."""
    text = value.strip()
    if text.startswith("["):
        text = text[1:].partition("]")[0]
    elif text.count(":") == 1:
        text = text.partition(":")[0]
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


def resolve(peer: str | None, forwarded_for: list[str], hops: int) -> _Address | None:
    """The caller's address given the socket peer, the header lines and our proxy count."""
    socket_address = _parse(peer) if peer else None
    if hops <= 0:
        return socket_address
    chain = [part for line in forwarded_for for part in line.split(",") if part.strip()]
    if len(chain) < hops:
        # The request did not come through all our proxies: believe only the socket.
        return socket_address
    return _parse(chain[-hops]) or socket_address


def client_address(request: HTTPConnection) -> _Address | None:
    return resolve(
        request.client.host if request.client else None,
        request.headers.getlist("x-forwarded-for"),
        settings.proxy_hops,
    )


def client_ip(request: HTTPConnection) -> str | None:
    """Text form for the INET column, or None when there is no real address."""
    address = client_address(request)
    return str(address) if address else None


def limiter_identity(request: HTTPConnection) -> str:
    """What to count against: an IPv4 address, or the /64 one IPv6 subscriber owns."""
    address = client_address(request)
    if address is None:
        return "unknown"
    if isinstance(address, ipaddress.IPv6Address):
        return str(ipaddress.ip_network((address, 64), strict=False))
    return str(address)
