"""In-memory Redis-like TTL cache with scoped prefix invalidation."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class CacheItem:
    """Cached entry with monotonic expiration timestamp."""

    value: Any
    expires_at: float


class TTLCache:
    """Thread-safe in-memory cache supporting TTL and region/prefix purging."""

    def __init__(self, default_ttl_seconds: int = 3600) -> None:
        self._default_ttl = default_ttl_seconds
        self._items: Dict[str, CacheItem] = {}
        self._lock = threading.RLock()

    def get(self, key: str) -> Optional[Any]:
        """Return cached value if present and not expired, else None."""
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            if time.monotonic() >= item.expires_at:
                del self._items[key]
                return None
            return item.value

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        """Store a value with a TTL."""
        ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl
        with self._lock:
            self._items[key] = CacheItem(value=value, expires_at=time.monotonic() + ttl)

    def delete(self, key: str) -> bool:
        """Delete a single key if present."""
        with self._lock:
            return self._items.pop(key, None) is not None

    def delete_by_prefix(self, prefixes: List[str]) -> int:
        """Delete all non-expired keys matching any prefix and return cleared count."""
        now = time.monotonic()
        with self._lock:
            keys_to_delete: List[str] = []
            for key, item in list(self._items.items()):
                if now >= item.expires_at:
                    del self._items[key]
                    continue
                if any(key.startswith(prefix) for prefix in prefixes):
                    keys_to_delete.append(key)
            for key in keys_to_delete:
                del self._items[key]
            return len(keys_to_delete)

    def count_valid(self) -> int:
        """Return number of currently valid (unexpired) cache entries."""
        now = time.monotonic()
        with self._lock:
            expired = [k for k, v in self._items.items() if now >= v.expires_at]
            for k in expired:
                del self._items[k]
            return len(self._items)

    def clear(self) -> int:
        """Clear all cache entries and return previous count."""
        with self._lock:
            count = self.count_valid()
            self._items.clear()
            return count
