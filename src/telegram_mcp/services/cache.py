"""Small in-memory TTL cache shared by list/search services."""

from __future__ import annotations

import copy
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

_MISS = object()


class TTLCache:
    """A tiny async-safe-enough cache for sequential MCP tool calls.

    Values are copied on get/set so callers cannot mutate cached data.
    """

    def __init__(
        self,
        ttl_seconds: float = 30.0,
        *,
        max_entries: int = 256,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.ttl_seconds = max(0.0, float(ttl_seconds))
        self.max_entries = max(1, int(max_entries))
        self._clock = clock or time.monotonic
        self._items: OrderedDict[Any, tuple[float, Any]] = OrderedDict()

    def get(self, key: Any) -> Any:
        if self.ttl_seconds <= 0:
            return _MISS
        entry = self._items.get(key)
        if entry is None:
            return _MISS
        expires_at, value = entry
        if expires_at <= self._clock():
            self._items.pop(key, None)
            return _MISS
        self._items.move_to_end(key)
        return copy.deepcopy(value)

    def set(self, key: Any, value: Any) -> None:
        if self.ttl_seconds <= 0:
            return
        self._items[key] = (self._clock() + self.ttl_seconds, copy.deepcopy(value))
        self._items.move_to_end(key)
        while len(self._items) > self.max_entries:
            self._items.popitem(last=False)

    def invalidate(self, prefix: str) -> None:
        for key in [
            key
            for key in self._items
            if (isinstance(key, tuple) and key and str(key[0]).startswith(prefix))
            or (isinstance(key, str) and key.startswith(prefix))
        ]:
            self._items.pop(key, None)

    def clear(self) -> None:
        self._items.clear()


def is_cache_miss(value: Any) -> bool:
    return value is _MISS


def get_cache(manager: Any) -> TTLCache:
    """Return the manager cache, creating one for lightweight test managers."""

    cache = getattr(manager, "cache", None)
    if isinstance(cache, TTLCache):
        return cache
    settings = getattr(manager, "settings", None)
    ttl = getattr(settings, "cache_ttl_seconds", 30.0) if settings is not None else 30.0
    cache = TTLCache(float(ttl))
    try:
        setattr(manager, "cache", cache)
    except Exception:
        pass
    return cache
