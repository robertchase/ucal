"""Tests for ucal.logic.formatter.

Tests run in a non-TTY context (pytest), so ANSI escapes are
disabled.  The plain fallback uses ``|`` for bars and bare text
for calendar names.
"""

from datetime import date

from ucal.logic.formatter import (
    _extract_sun_times,
    format_day,
    format_today,
    format_week,
)
from ucal.logic.transforms import EventInfo


def _timed_event(
    start: str = "2026-02-28T09:00:00-05:00",
    end: str = "2026-02-28T10:00:00-05:00",
    title: str = "Standup",
    calendar_name: str = "Work",
) -> EventInfo:
    """Create a timed EventInfo for testing."""
    return EventInfo(
        id="e1",
        title=title,
        start=start,
        end=end,
        all_day=False,
        calendar_id="cal1",
        calendar_name=calendar_name,
        calendar_color="#4285f4",
    )


def _allday_event(
    start: str = "2026-02-28",
    end: str = "2026-03-01",
    title: str = "Holiday",
    calendar_name: str = "Personal",
) -> EventInfo:
    """Create an all-day EventInfo for testing."""
    return EventInfo(
        id="e2",
        title=title,
        start=start,
        end=end,
        all_day=True,
        calendar_id="cal2",
        calendar_name=calendar_name,
        calendar_color="#0b8043",
    )


class TestFormatDay:
    """Tests for format_day."""

    def test_no_events(self) -> None:
        """Empty day shows '(no events)' placeholder."""
        result = format_day([], date(2026, 2, 28))
        assert "Sat Feb 28, 2026" in result
        assert "(no events)" in result

    def test_timed_event(self) -> None:
        """Timed event shows time range, title, and calendar name."""
        ev = _timed_event()
        result = format_day([ev], date(2026, 2, 28))
        assert "9:00 AM" in result
        assert "10:00 AM" in result
        assert "Standup" in result
        assert "Work" in result

    def test_allday_event(self) -> None:
        """All-day event shows 'All day' label."""
        ev = _allday_event()
        result = format_day([ev], date(2026, 2, 28))
        assert "All day" in result
        assert "Holiday" in result
        assert "Personal" in result

    def test_allday_before_timed(self) -> None:
        """All-day events appear before timed events."""
        allday = _allday_event()
        timed = _timed_event()
        result = format_day([timed, allday], date(2026, 2, 28))
        allday_pos = result.index("All day")
        timed_pos = result.index("9:00 AM")
        assert allday_pos < timed_pos

    def test_blank_line_between_sections(self) -> None:
        """A blank line separates all-day and timed events."""
        allday = _allday_event()
        timed = _timed_event()
        result = format_day([timed, allday], date(2026, 2, 28))
        lines = result.split("\n")
        allday_idx = next(i for i, line in enumerate(lines) if "All day" in line)
        timed_idx = next(i for i, line in enumerate(lines) if "9:00 AM" in line)
        # There should be a blank line between them
        assert any(lines[j] == "" for j in range(allday_idx + 1, timed_idx))

    def test_timed_events_sorted(self) -> None:
        """Timed events are sorted by start time."""
        early = _timed_event(
            start="2026-02-28T08:00:00-05:00",
            end="2026-02-28T09:00:00-05:00",
            title="Early",
        )
        late = _timed_event(
            start="2026-02-28T14:00:00-05:00",
            end="2026-02-28T15:00:00-05:00",
            title="Late",
        )
        result = format_day([late, early], date(2026, 2, 28))
        assert result.index("Early") < result.index("Late")

    def test_event_on_wrong_day_excluded(self) -> None:
        """Events not on the target date are excluded."""
        ev = _timed_event(
            start="2026-02-27T09:00:00-05:00",
            end="2026-02-27T10:00:00-05:00",
        )
        result = format_day([ev], date(2026, 2, 28))
        assert "(no events)" in result

    def test_no_calendar_name(self) -> None:
        """Events without a calendar name omit the calendar label."""
        ev = _timed_event(calendar_name="")
        result = format_day([ev], date(2026, 2, 28))
        assert "Standup" in result
        # Line should end with the title, no trailing calendar text
        timed_line = [line for line in result.split("\n") if "Standup" in line][0]
        assert timed_line.rstrip().endswith("Standup")

    def test_bar_character_present(self) -> None:
        """Each event line has a bar character (plain ``|`` in non-TTY)."""
        ev = _timed_event()
        result = format_day([ev], date(2026, 2, 28))
        timed_line = [line for line in result.split("\n") if "Standup" in line][0]
        assert "|" in timed_line


class TestFormatToday:
    """Tests for format_today."""

    def test_delegates_to_format_day(self) -> None:
        """format_today produces the same output as format_day."""
        ev = _timed_event()
        d = date(2026, 2, 28)
        assert format_today([ev], d) == format_day([ev], d)


class TestFormatWeek:
    """Tests for format_week."""

    def test_seven_days(self) -> None:
        """Week output contains all seven day headers."""
        result = format_week([], date(2026, 2, 23))  # Monday
        assert "Mon Feb 23, 2026" in result
        assert "Tue Feb 24, 2026" in result
        assert "Wed Feb 25, 2026" in result
        assert "Thu Feb 26, 2026" in result
        assert "Fri Feb 27, 2026" in result
        assert "Sat Feb 28, 2026" in result
        assert "Sun Mar 1, 2026" in result

    def test_events_placed_on_correct_day(self) -> None:
        """Events appear under the correct day header."""
        mon_ev = _timed_event(
            start="2026-02-23T10:00:00-05:00",
            end="2026-02-23T11:00:00-05:00",
            title="Monday meeting",
        )
        result = format_week([mon_ev], date(2026, 2, 23))
        # Monday should have the event
        mon_section = result.split("\n\n")[0]
        assert "Monday meeting" in mon_section
        # Tuesday should be empty
        tue_section = result.split("\n\n")[1]
        assert "(no events)" in tue_section

    def test_empty_week(self) -> None:
        """Empty week shows '(no events)' for every day."""
        result = format_week([], date(2026, 2, 23))
        assert result.count("(no events)") == 7


def _sun_event() -> EventInfo:
    """Create a sunrise/sunset all-day EventInfo for testing.

    Uses today's date because sun times are only rendered for today.
    """
    from datetime import timedelta

    today = date.today()
    tomorrow = today + timedelta(days=1)
    return EventInfo(
        id="sun1",
        title="Sunrise: 6:42am, Sunset: 6:03pm",
        start=today.isoformat(),
        end=tomorrow.isoformat(),
        all_day=True,
        calendar_id="sun_cal",
        calendar_name="Sunrise Sunset",
        calendar_color="#ff9800",
    )


class TestExtractSunTimes:
    """Tests for _extract_sun_times."""

    def test_match(self) -> None:
        """Extracts sunrise and sunset times from matching event."""
        ev = _sun_event()
        result = _extract_sun_times([ev])
        assert result is not None
        sunrise, sunset, matched = result
        assert sunrise == "6:42am"
        assert sunset == "6:03pm"
        assert matched is ev

    def test_no_match(self) -> None:
        """Returns None when no sunrise/sunset event exists."""
        ev = _timed_event()
        assert _extract_sun_times([ev]) is None

    def test_empty_list(self) -> None:
        """Returns None for empty event list."""
        assert _extract_sun_times([]) is None

    def test_varied_format(self) -> None:
        """Handles spacing variations in the title."""
        ev = EventInfo(
            id="sun2",
            title="Sunrise:  7:15 am, Sunset:  5:30 pm",
            start="2026-02-28",
            end="2026-03-01",
            all_day=True,
            calendar_id="sun_cal",
            calendar_name="Sun",
            calendar_color="#ff9800",
        )
        result = _extract_sun_times([ev])
        assert result is not None
        sunrise, sunset, _ = result
        assert sunrise == "7:15 am"
        assert sunset == "5:30 pm"


class TestSunriseSunsetFormatting:
    """Tests for sunrise/sunset display in day formatting."""

    def test_sun_event_excluded_from_events(self) -> None:
        """Sunrise/sunset event is not shown as a regular event line."""
        sun = _sun_event()
        today = date.today()
        result = format_day([sun], today)
        assert "Sunrise:" not in result
        assert "All day" not in result

    def test_sun_times_in_plain_output(self) -> None:
        """Plain output includes sunrise/sunset summary line."""
        sun = _sun_event()
        today = date.today()
        result = format_day([sun], today, plain=True)
        assert "sunrise 6:42am" in result
        assert "sunset 6:03pm" in result
        # Should not show as a regular event
        assert "All day" not in result

    def test_sun_with_other_events(self) -> None:
        """Sunrise/sunset is extracted while other events remain."""
        sun = _sun_event()
        today = date.today()
        today_iso = today.isoformat()
        ev = _timed_event(
            start=f"{today_iso}T09:00:00-05:00",
            end=f"{today_iso}T10:00:00-05:00",
        )
        result = format_day([sun, ev], today, plain=True)
        assert "sunrise 6:42am" in result
        assert "Standup" in result
        # The sun event title should not appear as a line
        assert "Sunrise:" not in result

    def test_no_events_placeholder_with_sun_only(self) -> None:
        """When sunrise/sunset is the only event, no '(no events)' shown."""
        sun = _sun_event()
        today = date.today()
        result = format_day([sun], today, plain=True)
        assert "(no events)" not in result

    def test_sun_not_extracted_for_other_days(self) -> None:
        """Sunrise/sunset is shown as a normal event on non-today dates."""
        from datetime import timedelta

        other = date(2026, 2, 28)
        next_day = other + timedelta(days=1)
        ev = EventInfo(
            id="sun1",
            title="Sunrise: 6:42am, Sunset: 6:03pm",
            start=other.isoformat(),
            end=next_day.isoformat(),
            all_day=True,
            calendar_id="sun_cal",
            calendar_name="Sunrise Sunset",
            calendar_color="#ff9800",
        )
        result = format_day([ev], other, plain=True)
        # On non-today dates, the event should render normally
        assert "All day" in result
