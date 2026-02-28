"""Tests for ucal.logic.transforms."""

from ucal.logic.transforms import (
    CalendarInfo,
    transform_calendars,
    transform_events,
)


class TestTransformCalendars:
    """Tests for transform_calendars()."""

    def test_transforms_calendar_list(self) -> None:
        """Transforms raw calendar entries into CalendarInfo models."""
        raw = [
            {"id": "primary", "summary": "My Calendar", "backgroundColor": "#1b887a"},
            {"id": "work", "summary": "Work", "backgroundColor": "#4285f4"},
        ]
        result = transform_calendars(raw)
        assert len(result) == 2
        assert result[0] == CalendarInfo(
            id="primary", name="My Calendar", color="#1b887a"
        )
        assert result[1] == CalendarInfo(id="work", name="Work", color="#4285f4")

    def test_default_color_when_missing(self) -> None:
        """Uses default blue when backgroundColor is absent."""
        raw = [{"id": "cal1", "summary": "No Color"}]
        result = transform_calendars(raw)
        assert result[0].color == "#4285f4"

    def test_empty_list(self) -> None:
        """Returns empty list for empty input."""
        assert transform_calendars([]) == []

    def test_missing_summary(self) -> None:
        """Uses empty string when summary is missing."""
        raw = [{"id": "cal1"}]
        result = transform_calendars(raw)
        assert result[0].name == ""


class TestTransformEvents:
    """Tests for transform_events()."""

    def test_timed_event(self) -> None:
        """Transforms a timed event with dateTime fields."""
        raw = [
            {
                "id": "evt1",
                "summary": "Lunch",
                "start": {"dateTime": "2026-02-27T12:00:00-05:00"},
                "end": {"dateTime": "2026-02-27T13:00:00-05:00"},
                "calendar_id": "primary",
                "calendar_name": "Personal",
                "calendar_color": "#1b887a",
            }
        ]
        result = transform_events(raw)
        assert len(result) == 1
        assert result[0].all_day is False
        assert result[0].start == "2026-02-27T12:00:00-05:00"
        assert result[0].end == "2026-02-27T13:00:00-05:00"
        assert result[0].title == "Lunch"

    def test_all_day_event(self) -> None:
        """Transforms an all-day event with date fields."""
        raw = [
            {
                "id": "evt2",
                "summary": "Holiday",
                "start": {"date": "2026-02-27"},
                "end": {"date": "2026-02-28"},
                "calendar_id": "primary",
                "calendar_name": "Personal",
                "calendar_color": "#1b887a",
            }
        ]
        result = transform_events(raw)
        assert len(result) == 1
        assert result[0].all_day is True
        assert result[0].start == "2026-02-27"
        assert result[0].end == "2026-02-28"

    def test_missing_summary_uses_placeholder(self) -> None:
        """Uses '(No title)' when summary is missing."""
        raw = [
            {
                "id": "evt3",
                "start": {"dateTime": "2026-02-27T10:00:00Z"},
                "end": {"dateTime": "2026-02-27T11:00:00Z"},
                "calendar_id": "primary",
                "calendar_name": "Cal",
                "calendar_color": "#4285f4",
            }
        ]
        result = transform_events(raw)
        assert result[0].title == "(No title)"

    def test_empty_list(self) -> None:
        """Returns empty list for empty input."""
        assert transform_events([]) == []

    def test_missing_calendar_metadata(self) -> None:
        """Uses defaults when calendar metadata is missing."""
        raw = [
            {
                "id": "evt4",
                "summary": "Test",
                "start": {"dateTime": "2026-02-27T09:00:00Z"},
                "end": {"dateTime": "2026-02-27T10:00:00Z"},
            }
        ]
        result = transform_events(raw)
        assert result[0].calendar_id == ""
        assert result[0].calendar_color == "#4285f4"
