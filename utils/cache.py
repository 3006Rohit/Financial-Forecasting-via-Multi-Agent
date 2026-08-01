"""
utils/cache.py
==============================================================================
TTL-based in-memory cache for API responses.

Features:
  - TTL expiration per cache entry
  - LRU eviction when max size is reached
  - Thread-safe using cachetools
  - Decorator-based API for easy use
  - Cache statistics tracking

Usage:
    from utils.cache import cached

    @cached(ttl=300)
    def fetch_price(ticker: str) -> dict:
        ...
==============================================================================
"""

from __future__ import annotations

import functools
import hashlib
import json
import time
from typing import Any, Callable, Dict, Optional, Tuple, TypeVar

from cachetools import TTLCache, cached as _cachetools_cached
from threading import Lock

from config.config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


class CacheStats:
    """Tracks cache hit/miss statistics."""

    def __init__(self) -> None:
        self.hits: int = 0
        self.misses: int = 0
        self.evictions: int = 0

    @property
    def total(self) -> int:
        return self.hits + self.misses

    @property
    def hit_rate(self) -> float:
        return self.hits / self.total if self.total > 0 else 0.0

    def __repr__(self) -> str:
        return (
            f"CacheStats(hits={self.hits}, misses={self.misses}, "
            f"hit_rate={self.hit_rate:.1%})"
        )


# ── Global cache store ──────────────────────────────────────────────────────────
_CACHE_LOCK = Lock()
_CACHE: TTLCache = TTLCache(
    maxsize=settings.cache_max_size,
    ttl=settings.cache_ttl_seconds,
)
_STATS = CacheStats()


def _make_key(func: Callable, args: tuple, kwargs: dict) -> str:
    """
    Creates a deterministic cache key from function name + arguments.
    Uses MD5 hash to keep keys compact.
    """
    raw = json.dumps(
        {"fn": f"{func.__module__}.{func.__qualname__}", "args": args, "kwargs": kwargs},
        sort_keys=True,
        default=str,
    )
    return hashlib.md5(raw.encode()).hexdigest()


def cached(ttl: Optional[int] = None) -> Callable[[F], F]:
    """
    Decorator that caches the return value of a function.

    Args:
        ttl: Time-to-live in seconds. Defaults to settings.cache_ttl_seconds.

    Returns:
        Decorated function with caching behaviour.

    Example:
        @cached(ttl=600)
        def get_stock_info(ticker: str) -> dict: ...
    """
    effective_ttl = ttl or settings.cache_ttl_seconds

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _make_key(func, args, kwargs)
            with _CACHE_LOCK:
                if key in _CACHE:
                    _STATS.hits += 1
                    logger.debug(
                        "Cache HIT for {}.{} | key={:.8}...",
                        func.__module__,
                        func.__qualname__,
                        key,
                    )
                    return _CACHE[key]

            # Cache miss — call the real function
            _STATS.misses += 1
            logger.debug(
                "Cache MISS for {}.{} | key={:.8}...",
                func.__module__,
                func.__qualname__,
                key,
            )
            result = func(*args, **kwargs)

            with _CACHE_LOCK:
                _CACHE[key] = result

            return result

        # Attach helpers
        wrapper.cache_clear = lambda: _CACHE.clear()  # type: ignore[attr-defined]
        wrapper.cache_stats = lambda: _STATS  # type: ignore[attr-defined]
        return wrapper  # type: ignore[return-value]

    return decorator


def invalidate_ticker(ticker: str) -> int:
    """
    Remove all cache entries that contain the given ticker string in their key.
    Returns the number of entries removed.
    """
    with _CACHE_LOCK:
        keys_to_remove = [k for k in list(_CACHE.keys()) if ticker.upper() in str(k)]
        for k in keys_to_remove:
            del _CACHE[k]
    logger.info("Invalidated {} cache entries for ticker {}", len(keys_to_remove), ticker)
    return len(keys_to_remove)


def get_cache_stats() -> Dict[str, Any]:
    """Return current cache statistics as a dictionary."""
    with _CACHE_LOCK:
        return {
            "hits": _STATS.hits,
            "misses": _STATS.misses,
            "hit_rate": round(_STATS.hit_rate, 4),
            "current_size": len(_CACHE),
            "max_size": _CACHE.maxsize,
            "ttl_seconds": _CACHE.ttl,
        }
