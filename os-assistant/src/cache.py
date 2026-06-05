from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass
from threading import Lock
import time
from typing import Generic, TypeVar


T = TypeVar("T")


@dataclass
class CacheStats:
    hits: int = 0
    misses: int = 0
    evictions: int = 0


class TTLCache(Generic[T]):
    def __init__(self, *, ttl_seconds: float, max_items: int) -> None:
        self.ttl_seconds = max(0.0, float(ttl_seconds))
        self.max_items = max(1, int(max_items))
        self._items: OrderedDict[str, tuple[float, T]] = OrderedDict()
        self._lock = Lock()
        self._stats = CacheStats()

    def _purge_expired_locked(self) -> None:
        if self.ttl_seconds <= 0:
            self._items.clear()
            return
        now = time.time()
        expired: list[str] = []
        for key, (expires_at, _) in self._items.items():
            if expires_at > now:
                break
            expired.append(key)
        for key in expired:
            self._items.pop(key, None)

    def get(self, key: str) -> T | None:
        with self._lock:
            self._purge_expired_locked()
            item = self._items.get(key)
            if item is None:
                self._stats.misses += 1
                return None
            expires_at, value = item
            if expires_at <= time.time():
                self._items.pop(key, None)
                self._stats.misses += 1
                return None
            self._items.move_to_end(key)
            self._stats.hits += 1
            return deepcopy(value)

    def set(self, key: str, value: T) -> None:
        with self._lock:
            self._purge_expired_locked()
            expires_at = time.time() + self.ttl_seconds if self.ttl_seconds > 0 else 0.0
            self._items[key] = (expires_at, deepcopy(value))
            self._items.move_to_end(key)
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)
                self._stats.evictions += 1

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            self._purge_expired_locked()
            return {
                "size": len(self._items),
                "hits": self._stats.hits,
                "misses": self._stats.misses,
                "evictions": self._stats.evictions,
            }
