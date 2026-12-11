from __future__ import annotations

import threading
import time
from abc import ABC, abstractmethod
from typing import Callable, Optional

from mylob.domain.model.values import FeedResult


class FeedCache(ABC):
    @abstractmethod
    def get(self, user_id: int, hub_key: str) -> Optional[FeedResult]: ...

    @abstractmethod
    def put(self, user_id: int, hub_key: str, result: FeedResult, ttl_seconds: int) -> None: ...


class InMemoryFeedCache(FeedCache):
    """Per-process TTL cache of full ranked lists (FR-23). Thread-safe.

    Swap for Redis behind the same interface if the app ever runs multi-process.
    """

    def __init__(self, max_entries: int = 10_000, clock: Callable[[], float] = time.monotonic) -> None:
        self._data: dict[tuple[int, str], tuple[float, FeedResult]] = {}
        self._lock = threading.Lock()
        self._max = max_entries
        self._clock = clock

    def get(self, user_id: int, hub_key: str) -> Optional[FeedResult]:
        with self._lock:
            entry = self._data.get((user_id, hub_key))
            if entry is None:
                return None
            expires_at, result = entry
            if expires_at <= self._clock():
                del self._data[(user_id, hub_key)]
                return None
            return result

    def put(self, user_id: int, hub_key: str, result: FeedResult, ttl_seconds: int) -> None:
        with self._lock:
            now = self._clock()
            if len(self._data) >= self._max:
                self._data = {k: v for k, v in self._data.items() if v[0] > now}
                while len(self._data) >= self._max:  # still full: evict oldest expiry
                    self._data.pop(min(self._data, key=lambda k: self._data[k][0]))
            self._data[(user_id, hub_key)] = (now + ttl_seconds, result)
