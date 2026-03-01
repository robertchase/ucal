"""Tests for ucal.logic.google_client."""

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from ucal.logic import google_client


@patch("ucal.logic.google_client.build")
class TestGetService:
    """Tests for get_service()."""

    def test_builds_fresh_service_each_call(self, mock_build: MagicMock) -> None:
        """Calls build() every time for thread safety (no caching)."""
        creds = MagicMock()
        google_client.get_service(creds)
        google_client.get_service(creds)

        assert mock_build.call_count == 2


@patch("ucal.logic.google_client.build")
class TestListCalendars:
    """Tests for list_calendars()."""

    def test_returns_calendar_items(self, mock_build: MagicMock) -> None:
        """Returns the items list from the calendarList response."""
        calendars = [
            {"id": "primary", "summary": "My Calendar"},
            {"id": "work@group.calendar.google.com", "summary": "Work"},
        ]
        mock_service = MagicMock()
        mock_service.calendarList().list().execute.return_value = {
            "items": calendars,
        }
        mock_build.return_value = mock_service

        result = google_client.list_calendars(MagicMock())
        assert result == calendars

    def test_returns_empty_list_when_no_items(self, mock_build: MagicMock) -> None:
        """Returns empty list when response has no items key."""
        mock_service = MagicMock()
        mock_service.calendarList().list().execute.return_value = {}
        mock_build.return_value = mock_service

        result = google_client.list_calendars(MagicMock())
        assert result == []


@patch("ucal.logic.google_client.build")
class TestListEvents:
    """Tests for list_events()."""

    def test_returns_events_single_page(self, mock_build: MagicMock) -> None:
        """Returns events from a single-page response."""
        events = [
            {"id": "evt1", "summary": "Lunch"},
            {"id": "evt2", "summary": "Meeting"},
        ]
        mock_service = MagicMock()
        mock_service.events().list().execute.return_value = {
            "items": events,
        }
        mock_build.return_value = mock_service

        result = google_client.list_events(
            MagicMock(),
            "primary",
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )
        assert result == events

    def test_handles_pagination(self, mock_build: MagicMock) -> None:
        """Collects events across multiple pages."""
        page1 = {"items": [{"id": "e1"}], "nextPageToken": "page2"}
        page2 = {"items": [{"id": "e2"}]}

        mock_service = MagicMock()
        mock_service.events().list().execute.side_effect = [page1, page2]
        mock_build.return_value = mock_service

        result = google_client.list_events(
            MagicMock(),
            "primary",
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )
        assert len(result) == 2
        assert result[0]["id"] == "e1"
        assert result[1]["id"] == "e2"


@patch("ucal.logic.google_client.list_events")
@patch("ucal.logic.google_client.list_calendars")
class TestListAllEvents:
    """Tests for list_all_events()."""

    def test_merges_events_from_multiple_calendars(
        self, mock_list_cals: MagicMock, mock_list_events: MagicMock
    ) -> None:
        """Merges events from all calendars with color metadata."""
        mock_list_cals.return_value = [
            {
                "id": "cal1",
                "summary": "Personal",
                "backgroundColor": "#1b887a",
                "selected": True,
            },
            {
                "id": "cal2",
                "summary": "Work",
                "backgroundColor": "#4285f4",
                "selected": True,
            },
        ]
        mock_list_events.side_effect = [
            [{"id": "e1", "summary": "Dentist"}],
            [{"id": "e2", "summary": "Standup"}],
        ]

        result = google_client.list_all_events(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )

        assert len(result) == 2
        # Concurrent execution may reorder results — sort for assertion
        result.sort(key=lambda e: e["id"])
        assert result[0]["calendar_name"] == "Personal"
        assert result[0]["calendar_color"] == "#1b887a"
        assert result[1]["calendar_name"] == "Work"
        assert result[1]["calendar_color"] == "#4285f4"

    def test_uses_default_color_when_missing(
        self, mock_list_cals: MagicMock, mock_list_events: MagicMock
    ) -> None:
        """Falls back to default blue when calendar has no backgroundColor."""
        mock_list_cals.return_value = [
            {"id": "cal1", "summary": "No Color", "selected": True}
        ]
        mock_list_events.return_value = [{"id": "e1", "summary": "Event"}]

        result = google_client.list_all_events(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )

        assert result[0]["calendar_color"] == "#4285f4"

    def test_fetches_all_calendars_concurrently(
        self, mock_list_cals: MagicMock, mock_list_events: MagicMock
    ) -> None:
        """Calls list_events for each calendar (thread pool)."""
        mock_list_cals.return_value = [
            {"id": "c1", "summary": "A", "selected": True},
            {"id": "c2", "summary": "B", "selected": True},
            {"id": "c3", "summary": "C", "selected": True},
        ]
        mock_list_events.return_value = []

        creds = MagicMock()
        t_min = datetime(2026, 2, 23, tzinfo=UTC)
        t_max = datetime(2026, 3, 2, tzinfo=UTC)

        google_client.list_all_events(creds, t_min, t_max)

        assert mock_list_events.call_count == 3
        called_cal_ids = {call.args[1] for call in mock_list_events.call_args_list}
        assert called_cal_ids == {"c1", "c2", "c3"}


@patch("ucal.logic.google_client.list_all_events")
@patch("ucal.logic.google_client.cache")
class TestListAllEventsCached:
    """Tests for list_all_events_cached()."""

    def test_returns_cached_on_hit(
        self, mock_cache: MagicMock, mock_list_all: MagicMock
    ) -> None:
        """Returns cached events without calling Google when cache hits."""
        mock_entry = MagicMock()
        mock_entry.events = [{"id": "cached"}]
        mock_entry.cached_at = "2026-02-28T12:00:00+00:00"
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = mock_entry

        events, cached_at = google_client.list_all_events_cached(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )

        assert events == [{"id": "cached"}]
        assert cached_at == "2026-02-28T12:00:00+00:00"
        mock_list_all.assert_not_called()

    def test_fetches_and_caches_on_miss(
        self, mock_cache: MagicMock, mock_list_all: MagicMock
    ) -> None:
        """Fetches from Google and stores in cache on a miss."""
        fresh_events = [{"id": "fresh"}]
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None
        mock_cache.put.return_value = "2026-02-28T12:00:00+00:00"
        mock_list_all.return_value = fresh_events

        events, cached_at = google_client.list_all_events_cached(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )

        assert events == fresh_events
        assert cached_at == "2026-02-28T12:00:00+00:00"
        mock_list_all.assert_called_once()
        mock_cache.put.assert_called_once_with("key", fresh_events)

    def test_bypasses_cache_on_refresh(
        self, mock_cache: MagicMock, mock_list_all: MagicMock
    ) -> None:
        """Skips cache and refetches when refresh=True."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.put.return_value = "2026-02-28T12:05:00+00:00"
        mock_list_all.return_value = [{"id": "fresh"}]

        events, cached_at = google_client.list_all_events_cached(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
            refresh=True,
        )

        assert events == [{"id": "fresh"}]
        assert cached_at == "2026-02-28T12:05:00+00:00"
        mock_cache.get.assert_not_called()
        mock_list_all.assert_called_once()
        mock_cache.put.assert_called_once_with("key", [{"id": "fresh"}])

    def test_falls_back_to_cache_on_fetch_error(
        self, mock_cache: MagicMock, mock_list_all: MagicMock
    ) -> None:
        """Returns stale cache when fetch fails and cached data exists."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None  # skipped on refresh path
        mock_list_all.side_effect = ConnectionError("no internet")

        stale_entry = MagicMock()
        stale_entry.events = [{"id": "stale"}]
        stale_entry.cached_at = "2026-02-27T08:00:00+00:00"
        mock_cache.get.return_value = stale_entry

        events, cached_at = google_client.list_all_events_cached(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
            refresh=True,
        )

        assert events == [{"id": "stale"}]
        assert cached_at == "2026-02-27T08:00:00+00:00"
        mock_cache.put.assert_not_called()

    def test_raises_on_fetch_error_with_no_cache(
        self, mock_cache: MagicMock, mock_list_all: MagicMock
    ) -> None:
        """Re-raises fetch error when no cached data exists."""
        mock_cache.cache_key.return_value = "key"
        mock_cache.get.return_value = None
        mock_list_all.side_effect = ConnectionError("no internet")

        try:
            google_client.list_all_events_cached(
                MagicMock(),
                datetime(2026, 2, 23, tzinfo=UTC),
                datetime(2026, 3, 2, tzinfo=UTC),
            )
            assert False, "Expected ConnectionError"
        except ConnectionError:
            pass

    def test_falls_back_on_miss_path(
        self, mock_cache: MagicMock, mock_list_all: MagicMock
    ) -> None:
        """Falls back to cache on the non-refresh path too."""
        mock_cache.cache_key.return_value = "key"
        # First get() returns None (cache miss), triggering fetch.
        # Fetch fails, second get() returns stale data.
        stale_entry = MagicMock()
        stale_entry.events = [{"id": "stale"}]
        stale_entry.cached_at = "2026-02-27T08:00:00+00:00"
        mock_cache.get.side_effect = [None, stale_entry]
        mock_list_all.side_effect = ConnectionError("no internet")

        events, cached_at = google_client.list_all_events_cached(
            MagicMock(),
            datetime(2026, 2, 23, tzinfo=UTC),
            datetime(2026, 3, 2, tzinfo=UTC),
        )

        assert events == [{"id": "stale"}]
        assert cached_at == "2026-02-27T08:00:00+00:00"
