"""Tests for ucal.api.routes_events."""

import json
from unittest.mock import MagicMock, patch

import pytest
from meander import HTTPException, Response

from ucal.api.routes_events import clear_cache, list_calendars, list_events


class TestListCalendars:
    """Tests for list_calendars handler."""

    def test_returns_calendars(self, mock_creds: MagicMock) -> None:
        """Returns transformed calendar list."""
        raw_cals = [
            {"id": "primary", "summary": "My Cal", "backgroundColor": "#1b887a"},
        ]
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=mock_creds,
            ),
            patch(
                "ucal.api.routes_events.google_client.list_calendars",
                return_value=raw_cals,
            ),
        ):
            result = list_calendars()
            assert len(result) == 1
            assert result[0]["name"] == "My Cal"

    def test_raises_401_when_unauthenticated(self) -> None:
        """Raises HTTPException 401 when no valid credentials exist."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=None,
            ),
            pytest.raises(HTTPException) as exc_info,
        ):
            list_calendars()
        assert exc_info.value.code == 401


class TestListEvents:
    """Tests for list_events handler."""

    def test_returns_events_with_cached_at_header(self, mock_creds: MagicMock) -> None:
        """Returns transformed events with X-Cached-At response header."""
        raw_events = [
            {
                "id": "evt1",
                "summary": "Meeting",
                "start": {"dateTime": "2026-02-27T10:00:00Z"},
                "end": {"dateTime": "2026-02-27T11:00:00Z"},
                "calendar_id": "primary",
                "calendar_name": "Work",
                "calendar_color": "#4285f4",
            },
        ]
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=mock_creds,
            ),
            patch(
                "ucal.api.routes_events.google_client.list_all_events_cached",
                return_value=(raw_events, "2026-02-28T15:00:00+00:00"),
            ),
        ):
            result = list_events(
                start="2026-02-23T00:00:00Z",
                end="2026-03-02T00:00:00Z",
            )
            assert isinstance(result, Response)
            assert result.headers["X-Cached-At"] == "2026-02-28T15:00:00+00:00"
            # content is bytes after meander serializes
            body = json.loads(result.content.decode("utf-8"))
            assert len(body) == 1
            assert body[0]["title"] == "Meeting"
            assert body[0]["all_day"] is False

    def test_passes_refresh_flag(self, mock_creds: MagicMock) -> None:
        """Passes the refresh param through to the cached fetcher."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=mock_creds,
            ),
            patch(
                "ucal.api.routes_events.google_client.list_all_events_cached",
                return_value=([], "2026-02-28T15:00:00+00:00"),
            ) as mock_cached,
        ):
            list_events(
                start="2026-02-23T00:00:00Z",
                end="2026-03-02T00:00:00Z",
                refresh=True,
            )
            _, kwargs = mock_cached.call_args
            assert kwargs["refresh"] is True

    def test_raises_400_for_bad_datetime(self, mock_creds: MagicMock) -> None:
        """Raises HTTPException for invalid datetime format."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=mock_creds,
            ),
            pytest.raises(HTTPException) as exc_info,
        ):
            list_events(start="not-a-date", end="also-not-a-date")
        assert exc_info.value.code == 400

    def test_raises_401_when_unauthenticated(self) -> None:
        """Raises HTTPException 401 when no valid credentials exist."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=None,
            ),
            pytest.raises(HTTPException) as exc_info,
        ):
            list_events(
                start="2026-02-23T00:00:00Z",
                end="2026-03-02T00:00:00Z",
            )
        assert exc_info.value.code == 401


class TestClearCache:
    """Tests for clear_cache handler."""

    def test_clears_cache(self, mock_creds: MagicMock) -> None:
        """Calls cache.clear() and returns status."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=mock_creds,
            ),
            patch("ucal.api.routes_events.cache.clear") as mock_clear,
        ):
            result = clear_cache()
            assert result["status"] == "cleared"
            mock_clear.assert_called_once()

    def test_raises_401_when_unauthenticated(self) -> None:
        """Raises HTTPException 401 when no valid credentials exist."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=None,
            ),
            pytest.raises(HTTPException) as exc_info,
        ):
            clear_cache()
        assert exc_info.value.code == 401
