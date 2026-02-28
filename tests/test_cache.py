"""Tests for ucal.logic.cache."""

import json
from datetime import UTC, datetime
from unittest.mock import patch

from ucal.logic import cache


class TestCacheKey:
    """Tests for cache_key()."""

    def test_builds_key_from_datetimes(self) -> None:
        """Joins ISO-format start and end with a pipe."""
        t_min = datetime(2026, 2, 23, tzinfo=UTC)
        t_max = datetime(2026, 3, 2, tzinfo=UTC)
        key = cache.cache_key(t_min, t_max)
        assert "|" in key
        assert "2026-02-23" in key
        assert "2026-03-02" in key


class TestGetPut:
    """Tests for get() and put()."""

    def test_returns_none_on_miss(self, tmp_path) -> None:
        """Returns None when no cached entry exists."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            assert cache.get("missing-key") is None

    def test_round_trips_events(self, tmp_path) -> None:
        """put() followed by get() returns a CacheEntry with the same events."""
        cache_file = tmp_path / "events.json"
        events = [{"id": "e1", "summary": "Lunch"}]
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.put("week1", events)
            entry = cache.get("week1")
            assert entry is not None
            assert entry.events == events

    def test_put_returns_timestamp(self, tmp_path) -> None:
        """put() returns an ISO 8601 timestamp string."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            ts = cache.put("k", [])
            # Should be parseable and recent
            parsed = datetime.fromisoformat(ts)
            assert parsed.year == datetime.now(UTC).year

    def test_get_returns_cached_at(self, tmp_path) -> None:
        """get() returns a CacheEntry with a cached_at timestamp."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.put("week1", [{"id": "e1"}])
            entry = cache.get("week1")
            assert entry is not None
            assert entry.cached_at != ""
            # Timestamp should be parseable
            datetime.fromisoformat(entry.cached_at)

    def test_stores_multiple_keys(self, tmp_path) -> None:
        """Multiple put() calls with different keys coexist."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.put("week1", [{"id": "e1"}])
            cache.put("week2", [{"id": "e2"}])
            assert cache.get("week1").events == [{"id": "e1"}]
            assert cache.get("week2").events == [{"id": "e2"}]

    def test_creates_parent_dirs(self, tmp_path) -> None:
        """put() creates parent directories if they don't exist."""
        cache_file = tmp_path / "sub" / "dir" / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.put("k", [])
            assert cache_file.exists()

    def test_handles_corrupt_file(self, tmp_path) -> None:
        """Returns None when the cache file contains invalid JSON."""
        cache_file = tmp_path / "events.json"
        cache_file.write_text("not json {{{")
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            assert cache.get("any") is None

    def test_handles_legacy_bare_list(self, tmp_path) -> None:
        """Handles old-format entries that are bare lists (no cached_at)."""
        cache_file = tmp_path / "events.json"
        cache_file.write_text(json.dumps({"old": [{"id": "e1"}]}))
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            entry = cache.get("old")
            assert entry is not None
            assert entry.events == [{"id": "e1"}]
            assert entry.cached_at == ""


class TestInvalidate:
    """Tests for invalidate()."""

    def test_removes_single_key(self, tmp_path) -> None:
        """Removes only the targeted key, leaves others intact."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.put("week1", [{"id": "e1"}])
            cache.put("week2", [{"id": "e2"}])
            cache.invalidate("week1")
            assert cache.get("week1") is None
            assert cache.get("week2").events == [{"id": "e2"}]

    def test_noop_on_missing_key(self, tmp_path) -> None:
        """Does not raise when the key doesn't exist."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.invalidate("nonexistent")  # should not raise


class TestClear:
    """Tests for clear()."""

    def test_removes_cache_file(self, tmp_path) -> None:
        """Deletes the entire cache file from disk."""
        cache_file = tmp_path / "events.json"
        cache_file.write_text(json.dumps({"k": []}))
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.clear()
            assert not cache_file.exists()

    def test_noop_when_no_file(self, tmp_path) -> None:
        """Does not raise when the cache file doesn't exist."""
        cache_file = tmp_path / "events.json"
        with patch.object(cache.CONFIG, "cache_path", str(cache_file)):
            cache.clear()  # should not raise
