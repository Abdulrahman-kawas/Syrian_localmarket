"""Answers that many people ask for, kept in memory for a moment."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from collections.abc import Hashable


class Kept[T]:
    """Values that live for some seconds, for a bounded number of keys, per process."""

    def __init__(self, seconds: float, most: int) -> None:
        self._seconds, self._most = seconds, most
        self._kept: OrderedDict[Hashable, tuple[float, T]] = OrderedDict()
        self._lock = threading.Lock()
        self._loading = [threading.Lock() for _ in range(32)]

    def loading(self, key: Hashable) -> threading.Lock:
        """Many ask for something that has just run out; whoever holds this one looks it up."""
        return self._loading[hash(key) % len(self._loading)]

    def get(self, key: Hashable) -> T | None:
        with self._lock:
            kept = self._kept.get(key)
            return kept[1] if kept and kept[0] > time.monotonic() else None

    def put(self, key: Hashable, value: T) -> None:
        with self._lock:
            self._kept[key] = (time.monotonic() + self._seconds, value)
            self._kept.move_to_end(key)
            while len(self._kept) > self._most:
                self._kept.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._kept.clear()
