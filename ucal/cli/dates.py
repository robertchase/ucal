"""Flexible date argument parsing for CLI commands.

Supports several shorthand formats so users can quickly
reference dates without typing full ISO strings:

- ``15``        → the 15th of this month
- ``3-15``      → March 15 of this year
- ``2026-3-15`` → March 15, 2026
- ``+3``        → 3 days from now
- ``_1``        → yesterday (``_`` prefix = days ago)
- ``yesterday`` → yesterday
- ``tomorrow``  → tomorrow
"""

from datetime import date, timedelta

import click

_NAMED = {
    "yesterday": -1,
    "tomorrow": 1,
}


def parse_date_arg(value: str | None) -> date:
    """Parse a flexible date string into a :class:`date`.

    Args:
        value: The raw argument string, or ``None`` for today.

    Returns:
        The resolved date.

    Raises:
        click.BadParameter: If the value cannot be parsed.
    """
    if value is None:
        return date.today()

    value = value.strip()

    # Named shortcuts
    if value.lower() in _NAMED:
        return date.today() + timedelta(days=_NAMED[value.lower()])

    # Relative offset: +N forward, _N backward
    if value.startswith("+") and value[1:].isdigit():
        return date.today() + timedelta(days=int(value[1:]))

    if value.startswith("_") and value[1:].isdigit():
        return date.today() - timedelta(days=int(value[1:]))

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
