"""Terminal formatting of calendar events for CLI output.

Supports ANSI 24-bit color and box-drawing when the output is a
TTY.  Falls back to plain text otherwise (e.g. piped to a file).
"""

import os
import sys
from datetime import UTC, date, datetime, timedelta

from ucal.logic.transforms import EventInfo

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTH_NAMES = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]

# Box-drawing characters
_BOX_TL = "\u256d"  # ╭
_BOX_TR = "\u256e"  # ╮
_BOX_BL = "\u2570"  # ╰
_BOX_BR = "\u256f"  # ╯
_BOX_H = "\u2500"  # ─
_BOX_V = "\u2502"  # │
_BOX_LT = "\u251c"  # ├
_BOX_RT = "\u2524"  # ┤

# ANSI escape helpers ──────────────────────────────────────────

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"


def _color_enabled() -> bool:
    """Return ``True`` when stdout is a TTY that likely supports color."""
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _term_width() -> int:
    """Return the terminal width, defaulting to 60."""
    try:
        return os.get_terminal_size().columns
    except (AttributeError, ValueError, OSError):
        return 60


def _fg_hex(hex_color: str) -> str:
    """Build an ANSI 24-bit foreground escape from a hex color.

    Args:
        hex_color: A CSS hex color like ``"#4285f4"``.

    Returns:
        ANSI escape sequence, or empty string if color is disabled.
    """
    if not _color_enabled():
        return ""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return ""
    r, g, b = int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:], 16)
    return f"\033[38;2;{r};{g};{b}m"


def _bold(text: str) -> str:
    """Wrap *text* in bold ANSI escapes if color is enabled."""
    if not _color_enabled():
        return text
    return f"{_BOLD}{text}{_RESET}"


def _dim(text: str) -> str:
    """Wrap *text* in dim ANSI escapes if color is enabled."""
    if not _color_enabled():
        return text
    return f"{_DIM}{text}{_RESET}"


def _color_bar(hex_color: str, char: str = "\u2588") -> str:
    """Return a colored bar character, or a plain ``|`` if no color.

    Args:
        hex_color: Calendar hex color.
        char: The character to colorize.

    Returns:
        Colored character string.
    """
    fg = _fg_hex(hex_color)
    if fg:
        return f"{fg}{char}{_RESET}"
    return "|"


# Visible-width helpers (ANSI-aware, wide-char-aware) ─────────


def _char_width(c: str) -> int:
    """Return the display width of a single character.

    Wide characters (CJK, emoji) occupy 2 terminal columns.

    Args:
        c: A single character.

    Returns:
        1 or 2.
    """
    import unicodedata

    eaw = unicodedata.east_asian_width(c)
    if eaw in ("W", "F"):
        return 2
    # Most emoji above U+1F000 render as 2 columns
    if ord(c) >= 0x1F000:
        return 2
    return 1


def _visible_len(text: str) -> int:
    """Return the visible column width of *text*, ignoring ANSI escapes.

    Accounts for wide characters (CJK, emoji) that occupy two columns.
    """
    import re

    stripped = re.sub(r"\033\[[0-9;]*m", "", text)
    return sum(_char_width(c) for c in stripped)


# Box helpers ──────────────────────────────────────────────────


def _box_top(width: int) -> str:
    """Top border: ``╭──…──╮``."""
    return f"{_BOX_TL}{_BOX_H * (width - 2)}{_BOX_TR}"


def _box_bottom(width: int, label: str = "") -> str:
    """Bottom border, optionally with an embedded label.

    Without a label: ``╰──────────────────────╯``
    With a label:    ``╰──────── cached 5m ago ╯``

    Args:
        width: Total box width including corners.
        label: Optional text to embed in the border.

    Returns:
        Bottom border string.
    """
    if not label:
        return f"{_BOX_BL}{_BOX_H * (width - 2)}{_BOX_BR}"
    # ╰─── label ─╯  — label sits near the right side
    label_text = f" {label} "
    label_len = len(label_text)
    left_dashes = width - 2 - label_len - 1  # -1 for trailing dash before ╯
    if left_dashes < 1:
        left_dashes = 1
    return f"{_BOX_BL}{_BOX_H * left_dashes}{_dim(label_text)}{_BOX_H}{_BOX_BR}"


def _box_divider(width: int) -> str:
    """Divider row: ``├──…──┤``."""
    return f"{_BOX_LT}{_BOX_H * (width - 2)}{_BOX_RT}"


def _visible_truncate(text: str, max_cols: int) -> str:
    """Truncate *text* to *max_cols* visible columns.

    Walks the string tracking column width vs. ANSI escape
    sequences and cuts at the column boundary, accounting for
    wide characters.

    Args:
        text: String that may contain ANSI escape sequences.
        max_cols: Maximum number of visible terminal columns.

    Returns:
        Truncated string with ANSI reset appended if cut.
    """
    import re

    cols = 0
    i = 0
    ansi_re = re.compile(r"\033\[[0-9;]*m")
    while i < len(text) and cols < max_cols:
        m = ansi_re.match(text, i)
        if m:
            i = m.end()
        else:
            w = _char_width(text[i])
            if cols + w > max_cols:
                break
            cols += w
            i += 1
    return text[:i] + _RESET if i < len(text) else text


def _box_row(text: str, width: int) -> str:
    """Wrap *text* in box side borders with padding.

    Truncates with an ellipsis if the visible text exceeds the
    available space, preserving ANSI escape integrity.

    Args:
        text: Content for the row.
        width: Total box width including borders.

    Returns:
        A row like ``│ text              │``.
    """
    inner = width - 4  # 2 borders + 2 padding spaces
    vis = _visible_len(text)
    if vis <= inner:
        pad = inner - vis
        return f"{_BOX_V} {text}{' ' * pad} {_BOX_V}"
    truncated = _visible_truncate(text, inner - 1)
    trunc_vis = _visible_len(truncated)
    pad = inner - trunc_vis - 1  # -1 for the ellipsis
    return f"{_BOX_V} {truncated}\u2026{' ' * max(pad, 0)} {_BOX_V}"


# Formatting helpers ───────────────────────────────────────────


def _format_date_header(d: date) -> str:
    """Format a date as ``Mon Feb 23, 2026`` (bold when color enabled).

    Args:
        d: The date to format.

    Returns:
        A human-readable date string.
    """
    weekday = DAY_NAMES[d.weekday()]
    month = MONTH_NAMES[d.month - 1]
    return _bold(f"{weekday} {month} {d.day}, {d.year}")


def _format_time(dt: datetime) -> str:
    """Format a datetime as a right-aligned 8-char time string.

    Examples: ``" 9:00 AM"``, ``"12:30 PM"``.

    Args:
        dt: The datetime to format.

    Returns:
        A time string padded to 8 characters.
    """
    hour = dt.hour % 12 or 12
    minute = f"{dt.minute:02d}"
    ampm = "AM" if dt.hour < 12 else "PM"
    return f"{hour}:{minute} {ampm}".rjust(8)


def _events_for_date(events: list[EventInfo], d: date) -> list[EventInfo]:
    """Filter events that fall on a specific date.

    All-day events match if the date is within ``[start, end)``.
    Timed events match if they start on the given date.

    Args:
        events: List of transformed events.
        d: The date to filter for.

    Returns:
        Events occurring on the given date.
    """
    result: list[EventInfo] = []
    d_str = d.isoformat()
    for ev in events:
        if ev.all_day:
            if ev.start <= d_str < ev.end:
                result.append(ev)
        else:
            ev_date = ev.start[:10]
            if ev_date == d_str:
                result.append(ev)
    return result


def _format_event_line(ev: EventInfo, *, allday: bool) -> str:
    """Format a single event as an inline string (no box borders).

    Args:
        ev: The event to format.
        allday: Whether this is an all-day event.

    Returns:
        Formatted event text with color bar and calendar name.
    """
    if allday:
        bar = _color_bar(ev.calendar_color, "\u2502")
        cal = _dim(ev.calendar_name) if ev.calendar_name else ""
        line = f"{bar} All day  {ev.title}"
    else:
        start = datetime.fromisoformat(ev.start)
        end = datetime.fromisoformat(ev.end)
        t_start = _format_time(start)
        t_end = _format_time(end)
        bar = _color_bar(ev.calendar_color, "\u2588")
        cal = _dim(ev.calendar_name) if ev.calendar_name else ""
        line = f"{bar} {t_start} \u2013 {t_end}  {ev.title}"

    if cal:
        line = f"{line}  {cal}"
    return line


# Cache age ────────────────────────────────────────────────────


def _format_cache_age(cached_at: str) -> str:
    """Format a ``cached_at`` ISO timestamp as a human-readable age.

    Args:
        cached_at: ISO 8601 timestamp string.

    Returns:
        A string like ``"cached 5m ago"`` or ``"cached just now"``.
    """
    if not cached_at:
        return ""
    try:
        cached_date = datetime.fromisoformat(cached_at)
    except (ValueError, TypeError):
        return ""
    age = datetime.now(UTC) - cached_date
    secs = int(age.total_seconds())
    if secs < 10:
        return "cached just now"
    if secs < 60:
        return f"cached {secs}s ago"
    mins = secs // 60
    if mins < 60:
        return f"cached {mins}m ago"
    hrs = mins // 60
    return f"cached {hrs}h {mins % 60}m ago"


# Public API ───────────────────────────────────────────────────


def format_day(
    events: list[EventInfo],
    d: date,
    *,
    plain: bool = False,
    cached_at: str = "",
) -> str:
    """Format one day's events as a boxed multi-line string.

    When color is enabled (and *plain* is ``False``), the output is
    wrapped in a box-drawing frame with a bold header.  When piped
    or when *plain* is ``True``, falls back to simple indented text.

    Args:
        events: All events (will be filtered to this date).
        d: The date to format.
        plain: Force plain text output (no box, no ANSI, no truncation).
        cached_at: ISO timestamp for cache age display.

    Returns:
        Formatted string with header and event lines.
    """
    day_events = _events_for_date(events, d)
    allday = [e for e in day_events if e.all_day]
    timed = sorted(
        [e for e in day_events if not e.all_day],
        key=lambda e: e.start,
    )

    if plain or not _color_enabled():
        return _format_day_plain(d, allday, timed, cached_at=cached_at)
    return _format_day_boxed(d, allday, timed, cached_at=cached_at)


def _format_event_plain(ev: EventInfo, *, allday: bool) -> str:
    """Format a single event as pure ASCII with no ANSI or unicode.

    Args:
        ev: The event to format.
        allday: Whether this is an all-day event.

    Returns:
        Plain ASCII event line.
    """
    if allday:
        line = f"| All day  {ev.title}"
    else:
        start = datetime.fromisoformat(ev.start)
        end = datetime.fromisoformat(ev.end)
        t_start = _format_time(start)
        t_end = _format_time(end)
        line = f"| {t_start} - {t_end}  {ev.title}"

    if ev.calendar_name:
        line = f"{line}  {ev.calendar_name}"
    return line


def _format_day_plain(
    d: date,
    allday: list[EventInfo],
    timed: list[EventInfo],
    *,
    cached_at: str = "",
) -> str:
    """Plain-text day format: pure ASCII, no ANSI escapes, no unicode.

    Args:
        d: The date.
        allday: All-day events for this date.
        timed: Timed events for this date, pre-sorted.
        cached_at: ISO timestamp for cache age display.

    Returns:
        Indented plain text.
    """
    weekday = DAY_NAMES[d.weekday()]
    month = MONTH_NAMES[d.month - 1]
    header = f"{weekday} {month} {d.day}, {d.year}"
    lines = [header]

    if not allday and not timed:
        lines.append("  (no events)")
    else:
        for ev in allday:
            lines.append(f"  {_format_event_plain(ev, allday=True)}")
        if allday and timed:
            lines.append("")
        for ev in timed:
            lines.append(f"  {_format_event_plain(ev, allday=False)}")

    age = _format_cache_age(cached_at)
    if age:
        lines.append(f"  ({age})")

    return "\n".join(lines)


def _format_day_boxed(
    d: date,
    allday: list[EventInfo],
    timed: list[EventInfo],
    *,
    cached_at: str = "",
) -> str:
    """Boxed day format with ANSI color for TTY output.

    Args:
        d: The date.
        allday: All-day events for this date.
        timed: Timed events for this date, pre-sorted.
        cached_at: ISO timestamp for cache age display.

    Returns:
        Box-framed string with colored bars.
    """
    width = min(_term_width(), 72)
    header = _format_date_header(d)

    lines = [_box_top(width)]
    lines.append(_box_row(header, width))
    lines.append(_box_divider(width))

    if not allday and not timed:
        lines.append(_box_row(_dim("(no events)"), width))
    else:
        for ev in allday:
            lines.append(_box_row(_format_event_line(ev, allday=True), width))
        if allday and timed:
            lines.append(_box_row("", width))
        for ev in timed:
            lines.append(_box_row(_format_event_line(ev, allday=False), width))

    age = _format_cache_age(cached_at)
    lines.append(_box_bottom(width, label=age))
    return "\n".join(lines)


def format_today(
    events: list[EventInfo],
    today: date,
    *,
    plain: bool = False,
    cached_at: str = "",
) -> str:
    """Format today's events for CLI output.

    Args:
        events: All events covering today's range.
        today: Today's date.
        plain: Force plain text output.
        cached_at: ISO timestamp for cache age display.

    Returns:
        Formatted string for a single day.
    """
    return format_day(events, today, plain=plain, cached_at=cached_at)


def format_week(
    events: list[EventInfo],
    week_start: date,
    *,
    plain: bool = False,
    cached_at: str = "",
) -> str:
    """Format a full week's events for CLI output.

    Produces seven day blocks (Monday through Sunday), separated
    by blank lines.  Cache age appears on the last day only.

    Args:
        events: All events covering the week range.
        week_start: Monday of the week.
        plain: Force plain text output.
        cached_at: ISO timestamp for cache age display.

    Returns:
        Formatted string with all seven days.
    """
    days = [week_start + timedelta(days=i) for i in range(7)]
    blocks = []
    for i, d in enumerate(days):
        age = cached_at if i == 6 else ""
        blocks.append(format_day(events, d, plain=plain, cached_at=age))
    return "\n\n".join(blocks)
