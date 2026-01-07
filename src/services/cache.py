"""Simple in-memory cache with TTL support."""

import logging
import time
from dataclasses import dataclass
from typing import Any, Generic, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class CacheEntry(Generic[T]):
    """A single cache entry with value and expiration time."""
    
    value: T
    expires_at: float
    
    def is_expired(self) -> bool:
        """Check if this entry has expired."""
        return time.monotonic() > self.expires_at


class Cache(Generic[T]):
    """Simple in-memory cache with TTL support.
    
    Thread-safe for read operations, but not for concurrent writes.
    For production use with async, consider using asyncio.Lock or Redis.
    """
    
    def __init__(self, ttl_seconds: int = 300, max_size: int = 10000):
        """Initialize the cache.
        
        Args:
            ttl_seconds: Time-to-live for cache entries in seconds.
            max_size: Maximum number of entries before cleanup.
        """
        self.ttl_seconds = ttl_seconds
        self.max_size = max_size
        self._cache: dict[str, CacheEntry[T]] = {}
        self._last_cleanup = time.monotonic()
        self._cleanup_interval = 60  # Cleanup every 60 seconds
    
    def get(self, key: str) -> Optional[T]:
        """Get a value from the cache.
        
        Args:
            key: Cache key.
            
        Returns:
            Cached value or None if not found/expired.
        """
        entry = self._cache.get(key)
        
        if entry is None:
            return None
        
        if entry.is_expired():
            del self._cache[key]
            return None
        
        return entry.value
    
    def set(self, key: str, value: T, ttl: Optional[int] = None) -> None:
        """Set a value in the cache.
        
        Args:
            key: Cache key.
            value: Value to cache.
            ttl: Optional custom TTL (uses default if not specified).
        """
        # Periodic cleanup
        self._maybe_cleanup()
        
        expires_at = time.monotonic() + (ttl or self.ttl_seconds)
        self._cache[key] = CacheEntry(value=value, expires_at=expires_at)
    
    def delete(self, key: str) -> bool:
        """Delete a key from the cache.
        
        Args:
            key: Cache key.
            
        Returns:
            True if the key was deleted, False if it didn't exist.
        """
        if key in self._cache:
            del self._cache[key]
            return True
        return False
    
    def clear(self) -> None:
        """Clear all entries from the cache."""
        self._cache.clear()
    
    def contains(self, key: str) -> bool:
        """Check if a key exists and is not expired.
        
        Args:
            key: Cache key.
            
        Returns:
            True if the key exists and is not expired.
        """
        return self.get(key) is not None
    
    def size(self) -> int:
        """Get the current number of entries in the cache."""
        return len(self._cache)
    
    def _maybe_cleanup(self) -> None:
        """Perform periodic cleanup of expired entries."""
        now = time.monotonic()
        
        # Only cleanup periodically or if cache is too large
        if (now - self._last_cleanup < self._cleanup_interval 
            and len(self._cache) < self.max_size):
            return
        
        self._cleanup()
        self._last_cleanup = now
    
    def _cleanup(self) -> None:
        """Remove all expired entries from the cache."""
        expired_keys = [
            key for key, entry in self._cache.items()
            if entry.is_expired()
        ]
        
        for key in expired_keys:
            del self._cache[key]
        
        if expired_keys:
            logger.debug(f"Cache cleanup: removed {len(expired_keys)} expired entries")


class ProcessedTradesCache:
    """Specialized cache for tracking processed trade IDs.
    
    Optimized for the duplicate detection use case.
    """
    
    def __init__(self, max_size: int = 10000, ttl_hours: int = 24):
        """Initialize the processed trades cache.
        
        Args:
            max_size: Maximum number of trade IDs to keep.
            ttl_hours: Hours to keep trade IDs before expiring.
        """
        self._cache: Cache[bool] = Cache(
            ttl_seconds=ttl_hours * 3600,
            max_size=max_size,
        )
    
    def is_processed(self, trade_id: str) -> bool:
        """Check if a trade has already been processed.
        
        Args:
            trade_id: The trade ID to check.
            
        Returns:
            True if already processed.
        """
        return self._cache.contains(trade_id)
    
    def mark_processed(self, trade_id: str) -> None:
        """Mark a trade as processed.
        
        Args:
            trade_id: The trade ID to mark.
        """
        self._cache.set(trade_id, True)
    
    def clear(self) -> None:
        """Clear all processed trades."""
        self._cache.clear()
    
    def size(self) -> int:
        """Get number of tracked trade IDs."""
        return self._cache.size()
