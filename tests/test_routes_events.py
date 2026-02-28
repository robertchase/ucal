"""Tests for ucal.api.routes_events."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


class TestListCalendars:
    """Tests for GET /api/calendars."""

    def test_returns_calendars(self, client: TestClient, mock_creds: MagicMock) -> None:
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
            resp = client.get("/api/calendars")
            assert resp.status_code == 200
            data = resp.json()
            assert len(data) == 1
            assert data[0]["name"] == "My Cal"

    def test_returns_401_when_unauthenticated(self, client: TestClient) -> None:
        """Returns 401 when no valid credentials exist."""
        with patch(
            "ucal.api.routes_events.auth.get_credentials",
            return_value=None,
        ):
            resp = client.get("/api/calendars")
            assert resp.status_code == 401


class TestListEvents:
    """Tests for GET /api/events."""

    def test_returns_events_with_cached_at_header(
        self, client: TestClient, mock_creds: MagicMock
    ) -> None:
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
            resp = client.get(
                "/api/events",
                params={
                    "start": "2026-02-23T00:00:00Z",
                    "end": "2026-03-02T00:00:00Z",
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            assert len(data) == 1
            assert data[0]["title"] == "Meeting"
            assert data[0]["all_day"] is False
            assert resp.headers["X-Cached-At"] == "2026-02-28T15:00:00+00:00"

    def test_passes_refresh_flag(
        self, client: TestClient, mock_creds: MagicMock
    ) -> None:
        """Passes the refresh query param through to the cached fetcher."""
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
            client.get(
                "/api/events",
                params={
                    "start": "2026-02-23T00:00:00Z",
                    "end": "2026-03-02T00:00:00Z",
                    "refresh": "true",
                },
            )
            _, kwargs = mock_cached.call_args
            assert kwargs["refresh"] is True

    def test_returns_422_without_params(
        self, client: TestClient, mock_creds: MagicMock
    ) -> None:
        """Returns 422 when start/end params are missing."""
        with patch(
            "ucal.api.routes_events.auth.get_credentials",
            return_value=mock_creds,
        ):
            resp = client.get("/api/events")
            assert resp.status_code == 422

    def test_returns_400_for_bad_datetime(
        self, client: TestClient, mock_creds: MagicMock
    ) -> None:
        """Returns 400 for invalid datetime format."""
        with patch(
            "ucal.api.routes_events.auth.get_credentials",
            return_value=mock_creds,
        ):
            resp = client.get(
                "/api/events",
                params={"start": "not-a-date", "end": "also-not-a-date"},
            )
            assert resp.status_code == 400

    def test_returns_401_when_unauthenticated(self, client: TestClient) -> None:
        """Returns 401 when no valid credentials exist."""
        with patch(
            "ucal.api.routes_events.auth.get_credentials",
            return_value=None,
        ):
            resp = client.get(
                "/api/events",
                params={
                    "start": "2026-02-23T00:00:00Z",
                    "end": "2026-03-02T00:00:00Z",
                },
            )
            assert resp.status_code == 401


class TestClearCache:
    """Tests for POST /api/cache/clear."""

    def test_clears_cache(self, client: TestClient, mock_creds: MagicMock) -> None:
        """Calls cache.clear() and returns status."""
        with (
            patch(
                "ucal.api.routes_events.auth.get_credentials",
                return_value=mock_creds,
            ),
            patch("ucal.api.routes_events.cache.clear") as mock_clear,
        ):
            resp = client.post("/api/cache/clear")
            assert resp.status_code == 200
            assert resp.json()["status"] == "cleared"
            mock_clear.assert_called_once()

    def test_returns_401_when_unauthenticated(self, client: TestClient) -> None:
        """Returns 401 when no valid credentials exist."""
        with patch(
            "ucal.api.routes_events.auth.get_credentials",
            return_value=None,
        ):
            resp = client.post("/api/cache/clear")
            assert resp.status_code == 401
