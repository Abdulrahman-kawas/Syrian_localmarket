"""Outside services, each behind a small interface and chosen by one environment key.

``<CAPABILITY>_PROVIDER`` picks the adapter; the default is always free and needs no
account. Every package exposes a factory (``storage()``, ``email()``, ``push()`` ...)
that returns the chosen adapter, or None when that capability is switched off. Adapters
raise ``ProviderError`` and nothing else, so callers decide what a failure means: no
outside service may ever block publishing, claiming or handing over food.
"""

from app.providers.base import ProviderError

__all__ = ["ProviderError"]
