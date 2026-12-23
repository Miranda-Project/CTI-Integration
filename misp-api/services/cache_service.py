"""Small in-memory TTL cache for low-risk MISP read responses."""

import json
import os
import threading
import time
from typing import Any, Dict, Hashable, Optional, Tuple


DEFAULT_TTL_SECONDS = int(os.getenv("MISP_API_CACHE_TTL_SECONDS", "5"))
MAX_ENTRIES = int(os.getenv("MISP_API_CACHE_MAX_ENTRIES", "256"))

_cache: Dict[Tuple[Hashable, ...], Tuple[float, Any]] = {}
_lock = threading.RLock()


def make_cache_key(*parts: Any) -> Tuple[Hashable, ...]:
    """Build a stable cache key from route/service arguments."""
    key_parts = []
    for part in parts:
        if isinstance(part, (str, int, float, bool, type(None))):
            key_parts.append(part)
        else:
            key_parts.append(json.dumps(part, sort_keys=True, default=str))
    return tuple(key_parts)


def get_cached(key: Tuple[Hashable, ...]) -> Optional[Any]:
    """Return a cached value when present and not expired."""
    now = time.monotonic()
    with _lock:
        entry = _cache.get(key)
        if not entry:
            return None

        expires_at, value = entry
        if expires_at <= now:
            _cache.pop(key, None)
            return None

        return value


def set_cached(key: Tuple[Hashable, ...], value: Any, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
    """Store a value for a short period."""
    if ttl_seconds <= 0:
        return

    with _lock:
        if len(_cache) >= MAX_ENTRIES:
            oldest_key = min(_cache, key=lambda item: _cache[item][0])
            _cache.pop(oldest_key, None)
        _cache[key] = (time.monotonic() + ttl_seconds, value)


def clear_cache() -> None:
    """Clear cached read responses after writes or publication changes."""
    with _lock:
        _cache.clear()
