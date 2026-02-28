"""Tests for ucal.logic.google_client."""

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from ucal.logic import google_client


@patch("ucal.logic.google_client.build")
class TestGetService:
    """Tests for get_service() caching behaviour."""

    def test_caches_service_by_token(self, mock_build: MagicMock) -> None:
        """Returns the same service object for repeated calls with same creds."""
        google_client._service_cache.clear()

        creds = MagicMock()
        creds.token = "tok-1"
        mock_build.return_value = MagicMock()

        svc1 = google_client.get_service(creds)
        svc2 = google_client.get_service(creds)

        assert svc1 is svc2
        mock_build.assert_called_once()

    def test_rebuilds_after_reauth(self, mock_build: MagicMock) -> None:
        """Rebuilds service when credentials change (new token)."""
        google_client._service_cache.clear()

        creds_old = MagicMock()
        creds_old.token = "tok-old"
        creds_new = MagicMock()
        creds_new.token = "tok-new"

        google_client.get_service(creds_old)
        google_client.get_service(creds_new)

        assert mock_build.call_count == 2
        # Only the new token's service should remain cached
        assert "tok-new" in google_client._service_cache
        assert "tok-old" not in google_client._service_cache


@patch("ucal.logic.google_client.build")
class TestListCalendars:
    """Tests for list_calendars()."""

    def test_returns_calendar_items(self, mock_build: MagicMock) -> None:
        """Returns the items list from the calendarList response."""
        google_client._service_cache.clear()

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
        google_client._service_cache.clear()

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
        google_client._service_cache.clear()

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
        google_client._service_cache.clear()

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
            {"id": "cal1", "summary": "Personal", "backgroundColor": "#1b887a"},
            {"id": "cal2", "summary": "Work", "backgroundColor": "#4285f4"},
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
        mock_list_cals.return_value = [{"id": "cal1", "summary": "No Color"}]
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
            {"id": "c1", "summary": "A"},
            {"id": "c2", "summary": "B"},
            {"id": "c3", "summary": "C"},
        ]
        mock_list_events.return_value = []

        creds = MagicMock()
        t_min = datetime(2026, 2, 23, tzinfo=UTC)
        t_max = datetime(2026, 3, 2, tzinfo=UTC)

        google_client.list_all_events(creds, t_min, t_max)

        assert mock_list_events.call_count == 3
        called_cal_ids = {call.args[1] for call in mock_list_events.call_args_list}
        assert called_cal_ids == {"c1", "c2", "c3"}
