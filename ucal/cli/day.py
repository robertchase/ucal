"""Day subcommand: display one or more days' events."""

from datetime import date, datetime, timedelta

import click

from ucal.cli.dates import parse_date_range
from ucal.logic import cache
from ucal.logic.formatter import format_today
from ucal.logic.transforms import transform_events


def _monday_of(d: datetime) -> datetime:
    """Return midnight Monday of the week containing *d*.

    Args:
        d: An aware datetime.

    Returns:
        Monday at midnight in the same timezone.
    """
    weekday = d.weekday()  # 0 = Monday
    monday = d - timedelta(days=weekday)
    return monday.replace(hour=0, minute=0, second=0, microsecond=0)


def _require_creds():
    """Load stored credentials or exit with an error message.

    Returns:
        Authenticated Google credentials.
    """
    from ucal.logic.auth import get_credentials

    creds = get_credentials()
    if creds is None:
        raise click.ClickException(
            "Not authenticated. Start the server and sign in first: "
            "uv run -m ucal.cli server"
        )
    return creds


def _weeks_covering(
    start: date, end: date, now: datetime
) -> list[tuple[datetime, datetime]]:
    """Return (monday, sunday+1) pairs for every week touched by the range.

    Args:
        start: First date in the range (inclusive).
        end: Last date in the range (inclusive).
        now: Current aware datetime (used for timezone).

    Returns:
        List of (week_start, week_end) datetime pairs.
    """
    weeks: list[tuple[datetime, datetime]] = []
    d = start
    seen: set[date] = set()
    while d <= end:
        dt = now.replace(
            year=d.year,
            month=d.month,
            day=d.day,
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )
        mon = _monday_of(dt)
        mon_date = mon.date()
        if mon_date not in seen:
            seen.add(mon_date)
            weeks.append((mon, mon + timedelta(days=7)))
        d += timedelta(days=7 - d.weekday())  # jump to next Monday
    return weeks


def _fetch_events(
    weeks: list[tuple[datetime, datetime]],
    refresh: bool,
    clear: bool,
) -> tuple[list[dict], str]:
    """Fetch raw events for all weeks, using cache where possible.

    Args:
        weeks: List of (week_start, week_end) pairs.
        refresh: Bypass cache.
        clear: Clear cache first.

    Returns:
        (combined_raw_events, cached_at) tuple.
    """
    if clear:
        cache.clear()

    all_raw: list[dict] = []
    cached_at = ""
    creds = None

    for week_start, week_end in weeks:
        key = cache.cache_key(week_start, week_end)
        hit = None if (refresh or clear) else cache.get(key)

        if hit is not None:
            all_raw.extend(hit.events)
            cached_at = cached_at or hit.cached_at
        else:
            from ucal.logic.google_client import list_all_events_cached

            if creds is None:
                creds = _require_creds()
            raw, ca = list_all_events_cached(creds, week_start, week_end, refresh=True)
            all_raw.extend(raw)
            cached_at = cached_at or ca

    return all_raw, cached_at


@click.command()
@click.argument("dates", nargs=-1)
@click.option(
    "-r", "--refresh", is_flag=True, help="Bypass cache and fetch from Google."
)
@click.option(
    "-c", "--clear", is_flag=True, help="Clear all cached data before fetching."
)
@click.option("--plain", is_flag=True, help="Plain text output (no box, no color).")
def day(dates: tuple[str, ...], refresh: bool, clear: bool, plain: bool) -> None:
    """Show events for one or more days (default: today).

    \b
    DATE formats:
      15           15th of this month
      3-15         March 15 this year
      2026-3-15    March 15, 2026
      +3           next 3 days
      _3           past 3 days
      _3 +3        3 days back through 3 days forward
      15 +3        3 days starting from the 15th
      tomorrow     tomorrow
      yesterday    yesterday
    """
    start, end = parse_date_range(dates)
    now = datetime.now().astimezone()

    weeks = _weeks_covering(start, end, now)
    raw, cached_at = _fetch_events(weeks, refresh, clear)
    events = transform_events(raw)

    parts: list[str] = []
    current = start
    while current <= end:
        parts.append(format_today(events, current, plain=plain, cached_at=cached_at))
        current += timedelta(days=1)

    click.echo("\n".join(parts))
