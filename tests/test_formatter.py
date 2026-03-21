"""Tests for ucal.logic.formatter.

Tests run in a non-TTY context (pytest), so ANSI escapes are
disabled.  The plain fallback uses ``|`` for bars and bare text
for calendar names.
"""

from datetime import date, timedelta

from ucal.logic.formatter import (
    _extract_age,
    _extract_doy,
    _extract_sun_times,
    _format_age_line,
    _format_birthday_plain,
    _is_birthday,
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


def _doy_event(day_num: int = 60, year: int = 2026) -> EventInfo:
    """Create a Day of Year all-day EventInfo for testing.

    Uses today's date because DOY is only extracted for today.
    """
    from datetime import timedelta

    today = date.today()
    tomorrow = today + timedelta(days=1)
    return EventInfo(
        id="doy1",
        title=f"Day {day_num} of {year}",
        start=today.isoformat(),
        end=tomorrow.isoformat(),
        all_day=True,
        calendar_id="doy_cal",
        calendar_name="Day of the Year",
        calendar_color="#9e69af",
    )


def _age_event(
    days: int = 12345,
    factors: str = "3 5 823",
) -> EventInfo:
    """Create an age all-day EventInfo for testing.

    Uses today's date because age is only extracted for today.
    """
    from datetime import timedelta

    today = date.today()
    tomorrow = today + timedelta(days=1)
    return EventInfo(
        id="age1",
        title=f"{days} {{{factors}}}",
        start=today.isoformat(),
        end=tomorrow.isoformat(),
        all_day=True,
        calendar_id="age_cal",
        calendar_name="age",
        calendar_color="#7986cb",
    )


def _prime_event() -> EventInfo:
    """Create a prime calendar all-day EventInfo for testing.

    Uses today's date because prime events are only hidden for today.
    """
    from datetime import timedelta

    today = date.today()
    tomorrow = today + timedelta(days=1)
    return EventInfo(
        id="prime1",
        title="12347 is prime",
        start=today.isoformat(),
        end=tomorrow.isoformat(),
        all_day=True,
        calendar_id="prime_cal",
        calendar_name="prime",
        calendar_color="#e67c73",
    )


class TestExtractDoy:
    """Tests for _extract_doy."""

    def test_match(self) -> None:
        """Extracts day number from matching event."""
        ev = _doy_event(60, 2026)
        result = _extract_doy([ev])
        assert result is not None
        day_num, matched = result
        assert day_num == 60
        assert matched is ev

    def test_no_match(self) -> None:
        """Returns None when no DOY event exists."""
        ev = _timed_event()
        assert _extract_doy([ev]) is None

    def test_empty_list(self) -> None:
        """Returns None for empty event list."""
        assert _extract_doy([]) is None

    def test_different_day_number(self) -> None:
        """Handles various day numbers."""
        ev = _doy_event(365, 2026)
        result = _extract_doy([ev])
        assert result is not None
        assert result[0] == 365


class TestExtractAge:
    """Tests for _extract_age."""

    def test_match(self) -> None:
        """Extracts days and factors from matching event."""
        ev = _age_event(12345, "3 5 823")
        result = _extract_age([ev])
        assert result is not None
        days, factors, matched = result
        assert days == 12345
        assert factors == [3, 5, 823]
        assert matched is ev

    def test_prime_number_numeric(self) -> None:
        """Handles a prime age with numeric factor."""
        ev = _age_event(12347, "12347")
        result = _extract_age([ev])
        assert result is not None
        days, factors, _ = result
        assert days == 12347
        assert factors == [12347]

    def test_prime_number_word(self) -> None:
        """Handles a prime age with 'prime' keyword."""
        ev = _age_event(20089, "prime")
        result = _extract_age([ev])
        assert result is not None
        days, factors, _ = result
        assert days == 20089
        assert factors == [20089]

    def test_no_match_wrong_calendar(self) -> None:
        """Returns None when calendar name is not 'age'."""
        from datetime import timedelta

        today = date.today()
        tomorrow = today + timedelta(days=1)
        ev = EventInfo(
            id="x",
            title="12345 {3 5 823}",
            start=today.isoformat(),
            end=tomorrow.isoformat(),
            all_day=True,
            calendar_id="other",
            calendar_name="Other",
            calendar_color="#000",
        )
        assert _extract_age([ev]) is None

    def test_empty_list(self) -> None:
        """Returns None for empty event list."""
        assert _extract_age([]) is None


class TestFormatAgeLine:
    """Tests for _format_age_line."""

    def test_composite(self) -> None:
        """Composite number shows factorization."""
        assert _format_age_line(12345, [3, 5, 823]) == "12345 = 3 × 5 × 823"

    def test_prime(self) -> None:
        """Prime number shows 'is Prime' label."""
        assert _format_age_line(12347, [12347]) == "12347 is Prime"

    def test_no_factors(self) -> None:
        """Empty factors shows just the number."""
        assert _format_age_line(12345, []) == "12345"

    def test_repeated_factors(self) -> None:
        """Repeated factors are shown individually."""
        assert _format_age_line(12, [2, 2, 3]) == "12 = 2 × 2 × 3"


class TestDoyFormatting:
    """Tests for Day of Year display in day formatting."""

    def test_doy_in_header_plain(self) -> None:
        """Plain output includes DOY in header."""
        doy = _doy_event(60)
        today = date.today()
        result = format_day([doy], today, plain=True)
        assert "(day 60)" in result

    def test_doy_hidden_as_event(self) -> None:
        """DOY event is not shown as a regular all-day event."""
        doy = _doy_event(60)
        today = date.today()
        result = format_day([doy], today, plain=True)
        assert "Day 60 of" not in result
        assert "All day" not in result

    def test_doy_not_extracted_for_other_days(self) -> None:
        """DOY is shown as a normal event on non-today dates."""
        from datetime import timedelta

        other = date(2026, 2, 28)
        next_day = other + timedelta(days=1)
        ev = EventInfo(
            id="doy1",
            title="Day 59 of 2026",
            start=other.isoformat(),
            end=next_day.isoformat(),
            all_day=True,
            calendar_id="doy_cal",
            calendar_name="Day of the Year",
            calendar_color="#9e69af",
        )
        result = format_day([ev], other, plain=True)
        assert "All day" in result
        assert "(day 59)" not in result


class TestAgeFormatting:
    """Tests for age display in day formatting."""

    def test_age_line_in_plain(self) -> None:
        """Plain output includes formatted age line."""
        ev = _age_event(12345, "3 5 823")
        today = date.today()
        result = format_day([ev], today, plain=True)
        assert "12345 = 3 × 5 × 823" in result

    def test_age_hidden_as_event(self) -> None:
        """Age event is not shown as a regular all-day event."""
        ev = _age_event(12345, "3 5 823")
        today = date.today()
        result = format_day([ev], today, plain=True)
        assert "All day" not in result
        assert "{" not in result

    def test_prime_age_in_plain(self) -> None:
        """Prime age shows 'is Prime' label."""
        ev = _age_event(12347, "12347")
        today = date.today()
        result = format_day([ev], today, plain=True)
        assert "12347 is Prime" in result

    def test_age_not_extracted_for_other_days(self) -> None:
        """Age is shown as a normal event on non-today dates."""
        from datetime import timedelta

        other = date(2026, 2, 28)
        next_day = other + timedelta(days=1)
        ev = EventInfo(
            id="age1",
            title="12345 {3 5 823}",
            start=other.isoformat(),
            end=next_day.isoformat(),
            all_day=True,
            calendar_id="age_cal",
            calendar_name="age",
            calendar_color="#7986cb",
        )
        result = format_day([ev], other, plain=True)
        assert "All day" in result


class TestPrimeCalendarHiding:
    """Tests for prime calendar event hiding."""

    def test_prime_hidden_today(self) -> None:
        """Prime calendar events are hidden for today."""
        ev = _prime_event()
        today = date.today()
        result = format_day([ev], today, plain=True)
        assert "prime" not in result.lower().split("\n", 1)[-1]
        assert "12347" not in result

    def test_prime_shown_other_days(self) -> None:
        """Prime calendar events are shown normally on non-today dates."""
        from datetime import timedelta

        other = date(2026, 2, 28)
        next_day = other + timedelta(days=1)
        ev = EventInfo(
            id="prime1",
            title="12347 is prime",
            start=other.isoformat(),
            end=next_day.isoformat(),
            all_day=True,
            calendar_id="prime_cal",
            calendar_name="prime",
            calendar_color="#e67c73",
        )
        result = format_day([ev], other, plain=True)
        assert "All day" in result

    def test_prime_hidden_with_age(self) -> None:
        """Both prime and age are handled together."""
        age = _age_event(12347, "12347")
        prime = _prime_event()
        today = date.today()
        result = format_day([age, prime], today, plain=True)
        assert "12347 is Prime" in result
        # Prime event's title should not appear
        assert "is prime" not in result


def _birthday_event(
    title: str = "John Smith",
    start: str | None = None,
    end: str | None = None,
) -> EventInfo:
    """Create a birthday all-day EventInfo for testing.

    Defaults to today's date because birthday rendering is not
    restricted to today (unlike sun/doy/age).
    """
    if start is None:
        start = date.today().isoformat()
    if end is None:
        end = (date.today() + timedelta(days=1)).isoformat()
    return EventInfo(
        id="bday1",
        title=title,
        start=start,
        end=end,
        all_day=True,
        calendar_id="bday_cal",
        calendar_name="Birthdays",
        calendar_color="#92e1c0",
    )


class TestIsBirthday:
    """Tests for _is_birthday."""

    def test_birthday_event(self) -> None:
        """Detects birthday calendar event."""
        ev = _birthday_event()
        assert _is_birthday(ev) is True

    def test_non_birthday_allday(self) -> None:
        """Regular all-day event is not a birthday."""
        ev = _allday_event()
        assert _is_birthday(ev) is False

    def test_timed_event_not_birthday(self) -> None:
        """Timed events are never birthdays."""
        ev = _timed_event()
        assert _is_birthday(ev) is False

    def test_case_insensitive(self) -> None:
        """Calendar name matching is case-insensitive."""
        ev = EventInfo(
            id="b1",
            title="Jane",
            start="2026-03-06",
            end="2026-03-07",
            all_day=True,
            calendar_id="cal",
            calendar_name="BIRTHDAYS",
            calendar_color="#000",
        )
        assert _is_birthday(ev) is True


class TestFormatBirthdayPlain:
    """Tests for _format_birthday_plain."""

    def test_cake_emoji_prefix(self) -> None:
        """Plain birthday shows cake emoji prefix."""
        ev = _birthday_event("Alice")
        result = _format_birthday_plain(ev)
        assert result == "\U0001f382 Alice"

    def test_no_allday_label(self) -> None:
        """Plain birthday omits 'All day' label."""
        ev = _birthday_event()
        result = _format_birthday_plain(ev)
        assert "All day" not in result

    def test_no_calendar_name(self) -> None:
        """Plain birthday omits calendar name."""
        ev = _birthday_event()
        result = _format_birthday_plain(ev)
        assert "Birthdays" not in result


class TestBirthdayFormatting:
    """Tests for birthday display in day formatting."""

    def test_birthday_in_plain_output(self) -> None:
        """Plain output shows birthday with cake emoji."""
        ev_dated = _birthday_event("Alice", start="2026-02-28", end="2026-03-01")
        result = format_day([ev_dated], date(2026, 2, 28), plain=True)
        assert "\U0001f382 Alice" in result
        assert "All day" not in result
        assert "Birthdays" not in result

    def test_birthday_before_allday(self) -> None:
        """Birthday appears before regular all-day events."""
        bday = _birthday_event("Alice", start="2026-02-28", end="2026-03-01")
        allday = _allday_event()  # defaults to 2026-02-28
        result = format_day([allday, bday], date(2026, 2, 28), plain=True)
        bday_pos = result.index("\U0001f382 Alice")
        allday_pos = result.index("All day")
        assert bday_pos < allday_pos

    def test_birthday_before_timed(self) -> None:
        """Birthday appears before timed events."""
        bday = _birthday_event("Alice", start="2026-02-28", end="2026-03-01")
        timed = _timed_event()
        result = format_day([timed, bday], date(2026, 2, 28), plain=True)
        bday_pos = result.index("\U0001f382 Alice")
        timed_pos = result.index("9:00 AM")
        assert bday_pos < timed_pos

    def test_birthday_on_non_today(self) -> None:
        """Birthday rendering works on non-today dates too."""
        bday = _birthday_event("Bob", start="2026-02-28", end="2026-03-01")
        result = format_day([bday], date(2026, 2, 28), plain=True)
        assert "\U0001f382 Bob" in result
        assert "All day" not in result

    def test_birthday_before_age(self) -> None:
        """Birthday floats above the age line."""
        age = _age_event(12345, "3 5 823")
        today = date.today()
        bday_today = _birthday_event(
            "Alice",
            start=today.isoformat(),
            end=(today + timedelta(days=1)).isoformat(),
        )
        result = format_day([age, bday_today], today, plain=True)
        bday_pos = result.index("\U0001f382 Alice")
        age_pos = result.index("12345")
        assert bday_pos < age_pos

    def test_no_events_not_shown_with_birthday(self) -> None:
        """No '(no events)' placeholder when birthday exists."""
        bday = _birthday_event("Alice", start="2026-02-28", end="2026-03-01")
        result = format_day([bday], date(2026, 2, 28), plain=True)
        assert "(no events)" not in result

    def test_multiple_birthdays(self) -> None:
        """Multiple birthdays all appear."""
        b1 = _birthday_event("Alice", start="2026-02-28", end="2026-03-01")
        b2 = EventInfo(
            id="bday2",
            title="Bob",
            start="2026-02-28",
            end="2026-03-01",
            all_day=True,
            calendar_id="bday_cal",
            calendar_name="Birthdays",
            calendar_color="#92e1c0",
        )
        result = format_day([b1, b2], date(2026, 2, 28), plain=True)
        assert "\U0001f382 Alice" in result
        assert "\U0001f382 Bob" in result


class TestAllSpecialEventsTogether:
    """Tests for combined special event handling."""

    def test_all_specials_today(self) -> None:
        """All special events are extracted and displayed for today."""
        sun = _sun_event()
        doy = _doy_event(60)
        age = _age_event(12345, "3 5 823")
        prime = _prime_event()
        today = date.today()
        result = format_day([sun, doy, age, prime], today, plain=True)
        assert "(day 60)" in result
        assert "sunrise 6:42am" in result
        assert "sunset 6:03pm" in result
        assert "12345 = 3 × 5 × 823" in result
        assert "All day" not in result
        assert "(no events)" not in result

    def test_specials_with_regular_events(self) -> None:
        """Special events coexist with regular events."""
        sun = _sun_event()
        doy = _doy_event(60)
        age = _age_event(12345, "3 5 823")
        today = date.today()
        today_iso = today.isoformat()
        ev = _timed_event(
            start=f"{today_iso}T09:00:00-05:00",
            end=f"{today_iso}T10:00:00-05:00",
        )
        regular_allday = _allday_event(
            start=today_iso,
            end=(today + timedelta(days=1)).isoformat(),
        )
        result = format_day([sun, doy, age, ev, regular_allday], today, plain=True)
        assert "(day 60)" in result
        assert "sunrise 6:42am" in result
        assert "12345 = 3 × 5 × 823" in result
        assert "Standup" in result
        assert "Holiday" in result

    def test_birthday_with_all_specials(self) -> None:
        """Birthday floats above age when all specials present."""
        sun = _sun_event()
        doy = _doy_event(60)
        age = _age_event(12345, "3 5 823")
        today = date.today()
        bday = _birthday_event(
            "Alice",
            start=today.isoformat(),
            end=(today + timedelta(days=1)).isoformat(),
        )
        result = format_day([sun, doy, age, bday], today, plain=True)
        assert "\U0001f382 Alice" in result
        bday_pos = result.index("\U0001f382 Alice")
        age_pos = result.index("12345")
        assert bday_pos < age_pos
        assert "(day 60)" in result
        assert "sunrise 6:42am" in result

    def test_only_specials_no_empty_placeholder(self) -> None:
        """No '(no events)' when only special events exist."""
        doy = _doy_event(60)
        today = date.today()
        result = format_day([doy], today, plain=True)
        assert "(no events)" not in result
