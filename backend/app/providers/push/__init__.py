"""Push notifications. A push is a hint; the in-app inbox stays the source of truth."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from typing import Protocol

from app.core.config import settings


@dataclass(frozen=True)
class PushMessage:
    token: str
    platform: str  # "android" or "ios"
    title: str
    body: str
    data: dict[str, str] = field(default_factory=dict)


class PushOutcome(Enum):
    sent = "sent"
    failed = "failed"  # worth another try later
    unregistered = "unregistered"  # the app is gone from that phone: forget the token


class Push(Protocol):
    def send(self, messages: list[PushMessage]) -> list[PushOutcome]:
        """Deliver each message and report one outcome per message, in order."""
        ...


@lru_cache
def push() -> Push | None:
    if settings.push_provider == "expo":
        from app.providers.push.expo import ExpoPush

        return ExpoPush(access_token=settings.expo_access_token)
    if settings.push_provider == "azure_nh":
        from app.providers.push.azure_hub import AzureHubPush

        return AzureHubPush(
            connection_string=settings.azure_notification_hubs_connection_string,
            hub=settings.azure_notification_hubs_hub_name,
        )
    return None
