"""Flexible date argument parsing for CLI commands.

Supports several shorthand formats so users can quickly
reference dates without typing full ISO strings:

- ``15``        → the 15th of this month
- ``3-15``      → March 15 of this year
- ``2026-3-15`` → March 15, 2026
- ``+3``        → 3 units from now (days or weeks)
- ``_1``        → 1 unit ago (days or weeks)
- ``yesterday`` → yesterday
- ``tomorrow``  → tomorrow

The ``unit`` parameter controls what ``+N`` / ``_N`` mean:
``"days"`` (default) or ``"weeks"``.

For the ``day`` command, ``parse_date_range`` interprets offsets
as multi-day spans:

- ``+3``      → next 3 days (today through today+2)
- ``_3``      → past 3 days (today-2 through today)
- ``_3 +3``   → 3 days back through 3 days forward
- ``15 +3``   → 3 days starting from the 15th
"""

from datetime import date, timedelta

import click

_NAMED = {
    "yesterday": -1,
    "tomorrow": 1,
}


def parse_date_arg(value: str | None, unit: str = "days") -> date:
    """Parse a flexible date string into a :class:`date`.

    Args:
        value: The raw argument string, or ``None`` for today.
        unit: What ``+N`` / ``_N`` offsets count —
              ``"days"`` (default) or ``"weeks"``.

    Returns:
        The resolved date.

    Raises:
        click.BadParameter: If the value cannot be parsed.
    """
    if value is None:
        return date.today()

    value = value.strip()

    # Named shortcuts (always in days)
    if value.lower() in _NAMED:
        return date.today() + timedelta(days=_NAMED[value.lower()])

    # Relative offset: +N forward, _N backward
    if value.startswith("+") and value[1:].isdigit():
        n = int(value[1:])
        delta = timedelta(weeks=n) if unit == "weeks" else timedelta(days=n)
        return date.today() + delta

    if value.startswith("_") and value[1:].isdigit():
        n = int(value[1:])
        delta = timedelta(weeks=n) if unit == "weeks" else timedelta(days=n)
        return date.today() - delta

    parts = value.split("-")

    try:
        if len(parts) == 1:
            # Bare number → day of this month
            today = date.today()
            return today.replace(day=int(parts[0]))

        if len(parts) == 2:
            # month-day → this year
            today = date.today()
            return date(today.year, int(parts[0]), int(parts[1]))

        if len(parts) == 3:
            # year-month-day
            return date(int(parts[0]), int(parts[1]), int(parts[2]))

    except (ValueError, OverflowError):
        pass

    raise click.BadParameter(
        f"Cannot parse date: {value!r}.  "
        "Use DAY, MONTH-DAY, YEAR-MONTH-DAY, +N, _N, "
        "yesterday, or tomorrow."
    )


def _is_offset(value: str) -> bool:
    """Return True if *value* is a ``+N`` or ``_N`` offset string."""
    if len(value) < 2:
        return False
    return (value[0] in ("+", "_")) and value[1:].isdigit()


def parse_date_range(args: tuple[str, ...]) -> tuple[date, date]:
    """Parse one or two CLI arguments into a date range.

    Offsets are interpreted as *spans* rather than single-day jumps:

    - No args → ``(today, today)``
    - Single non-offset → ``(d, d)``
    - ``+N`` → ``(today, today + N - 1)``
    - ``_N`` → ``(today - N + 1, today)``
    - ``_M +N`` → ``(today - M, today + N)``
    - ``<date> +N`` → ``(date, date + N - 1)``

    Args:
        args: Zero, one, or two positional argument strings.

    Returns:
        ``(start_date, end_date)`` inclusive on both ends.

    Raises:
        click.BadParameter: On invalid input.
    """
    if len(args) == 0:
        today = date.today()
        return (today, today)

    if len(args) == 1:
        raw = args[0].strip()
        if raw.startswith("+") and raw[1:].isdigit():
            n = int(raw[1:])
            today = date.today()
            return (today, today + timedelta(days=max(n - 1, 0)))
        if raw.startswith("_") and raw[1:].isdigit():
            n = int(raw[1:])
            today = date.today()
            return (today - timedelta(days=max(n - 1, 0)), today)
        d = parse_date_arg(raw)
        return (d, d)

    if len(args) == 2:
        first, second = args[0].strip(), args[1].strip()

        # _M +N  → (today - M, today + N)
        if _is_offset(first) and _is_offset(second):
            today = date.today()
            if first.startswith("_") and second.startswith("+"):
                m = int(first[1:])
                n = int(second[1:])
                return (today - timedelta(days=m), today + timedelta(days=n))
            raise click.BadParameter(
                f"Two-offset range must be _M +N, got {first!r} {second!r}."
            )

        # <date> +N  → (date, date + N - 1)
        if not _is_offset(first) and _is_offset(second):
            anchor = parse_date_arg(first)
            if second.startswith("+") and second[1:].isdigit():
                n = int(second[1:])
                return (anchor, anchor + timedelta(days=max(n - 1, 0)))
            raise click.BadParameter(f"Second argument must be +N, got {second!r}.")

        raise click.BadParameter(f"Cannot parse date range: {first!r} {second!r}.")

    raise click.BadParameter("Too many date arguments (expected 0-2).")
