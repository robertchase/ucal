"""File-backed event cache.

Stores fetched calendar events as JSON on disk so that both the
web server and CLI commands can share cached data across processes.

Each cache entry stores the events alongside a ``cached_at`` ISO
timestamp so consumers can display how fresh the data is.

Cache file location is controlled by ``CONFIG.cache_path``
(default ``~/.cache/ucal/events.json``).
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ucal import config as CONFIG


@dataclass
class CacheEntry:
    """A cached list of events with a timestamp."""

    events: list[dict]
    cached_at: str  # ISO 8601 timestamp


def cache_key(time_min: datetime, time_max: datetime) -> str:
    """Build a cache key from a time range.

    Uses date-only strings (no time or timezone) joined by ``|``
    so that the CLI and web server produce identical keys regardless
    of how the timezone offset is represented (avoids DST mismatch).

    Args:
        time_min: Start of the time range.
        time_max: End of the time range.

    Returns:
        A string key like ``"2026-02-23|2026-03-02"``.
    """
    return f"{time_min.strftime('%Y-%m-%d')}|{time_max.strftime('%Y-%m-%d')}"


def _read_store() -> dict[str, dict]:
    """Read the entire cache file from disk.

    Returns:
        The parsed cache dict, or an empty dict if the file
        is missing or corrupt.
    """
    path = Path(CONFIG.cache_path)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return {}


def _write_store(store: dict[str, dict]) -> None:
    """Write the cache dict to disk, creating parent dirs if needed.

    Args:
        store: The full cache dict to persist.
    """
    path = Path(CONFIG.cache_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(store))


def get(key: str) -> CacheEntry | None:
    """Retrieve cached events for a cache key.

    Args:
        key: Cache key (from :func:`cache_key`).

    Returns:
        A :class:`CacheEntry` with events and timestamp, or ``None``
        on a cache miss.
    """
    store = _read_store()
    entry = store.get(key)
    if entry is None:
        return None
    # Handle legacy entries that are bare lists (no cached_at)
    if isinstance(entry, list):
        return CacheEntry(events=entry, cached_at="")
    return CacheEntry(
        events=entry.get("events", []),
        cached_at=entry.get("cached_at", ""),
    )


def put(key: str, events: list[dict]) -> str:
    """Store events in the cache under the given key.

    Args:
        key: Cache key (from :func:`cache_key`).
        events: List of raw event dicts to cache.

    Returns:
        The ISO 8601 timestamp recorded for this entry.
    """
    now = datetime.now(UTC).isoformat()
    store = _read_store()
    store[key] = {"events": events, "cached_at": now}
    _write_store(store)
    return now


def invalidate(key: str) -> None:
    """Remove a single entry from the cache.

    No-op if the key doesn't exist.

    Args:
        key: Cache key to remove.
    """
    store = _read_store()
    if key in store:
        del store[key]
        _write_store(store)


def clear() -> None:
    """Remove the entire cache file from disk."""
    path = Path(CONFIG.cache_path)
    if path.exists():
        path.unlink()
