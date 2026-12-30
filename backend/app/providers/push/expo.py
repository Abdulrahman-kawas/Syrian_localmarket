"""Expo push service: free, reaches Android and iPhone with one token format."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.logging import get_logger
from app.providers.base import ProviderError, http_client, request_json
from app.providers.push import PushMessage, PushOutcome

logger = get_logger("app.push.expo")

_URL = "https://exp.host/--/api/v2/push/send"
_BATCH = 100  # the service's own limit per request


class ExpoPush:
    def __init__(self, *, access_token: str = "", client: httpx.Client | None = None) -> None:
        self._headers = {"Authorization": f"Bearer {access_token}"} if access_token else {}
        self._client = client or http_client()

    def send(self, messages: list[PushMessage]) -> list[PushOutcome]:
        outcomes: list[PushOutcome] = []
        for start in range(0, len(messages), _BATCH):
            batch = messages[start : start + _BATCH]
            try:
                tickets = self._send_batch(batch)
            except ProviderError as exc:
                logger.error("push_batch_failed", exc_info=exc)
                tickets = [PushOutcome.failed] * len(batch)
            outcomes += tickets
        return outcomes

    def _send_batch(self, batch: list[PushMessage]) -> list[PushOutcome]:
        answer = request_json(
            self._client,
            "expo",
            "POST",
            _URL,
            headers=self._headers,
            json=[
                {
                    "to": message.token,
                    "title": message.title,
                    "body": message.body,
                    "data": message.data,
                    "sound": "default",
                    "priority": "high",
                }
                for message in batch
            ],
        )
        tickets = answer.get("data")
        if not isinstance(tickets, list) or len(tickets) != len(batch):
            raise ProviderError("expo answered with an unexpected shape")
        return [_outcome(ticket) for ticket in tickets]


def _outcome(ticket: dict[str, Any]) -> PushOutcome:
    if ticket.get("status") == "ok":
        return PushOutcome.sent
    if (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
        return PushOutcome.unregistered
    return PushOutcome.failed
