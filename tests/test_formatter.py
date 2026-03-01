"""Tests for ucal.logic.formatter.

Tests run in a non-TTY context (pytest), so ANSI escapes are
disabled.  The plain fallback uses ``|`` for bars and bare text
for calendar names.
"""

from datetime import date

from ucal.logic.formatter import format_day, format_today, format_week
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
