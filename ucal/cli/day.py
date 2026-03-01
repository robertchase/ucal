"""Day subcommand: display a single day's events."""

from datetime import datetime, timedelta

import click

from ucal.cli.dates import parse_date_arg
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


@click.command()
@click.argument("date", default=None, required=False)
@click.option("--refresh", is_flag=True, help="Bypass cache and fetch from Google.")
@click.option("--plain", is_flag=True, help="Plain text output (no box, no color).")
def day(date: str | None, refresh: bool, plain: bool) -> None:
    """Show events for a day (default: today).

    \b
    DATE formats:
      15           15th of this month
      3-15         March 15 this year
      2026-3-15    March 15, 2026
      +3           3 days from now
      _1           yesterday (1 day ago)
      tomorrow     tomorrow
      yesterday    yesterday
    """
    target = parse_date_arg(date)

    now = datetime.now().astimezone()
    target_dt = now.replace(
        year=target.year,
        month=target.month,
        day=target.day,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    week_start = _monday_of(target_dt)
    week_end = week_start + timedelta(days=7)

    key = cache.cache_key(week_start, week_end)

    hit = None if refresh else cache.get(key)

    if hit is not None:
        raw = hit.events
        cached_at = hit.cached_at
    else:
        # Auto-refresh when the target is in the current week;
        # for other weeks, require an explicit --refresh.
        current_week_start = _monday_of(now)
        if not refresh and week_start != current_week_start:
            click.echo("No cached data. Run with --refresh or use the web UI.")
            return

        from ucal.logic.google_client import list_all_events_cached

        creds = _require_creds()
        raw, cached_at = list_all_events_cached(
            creds, week_start, week_end, refresh=True
        )

    events = transform_events(raw)
    click.echo(format_today(events, target, plain=plain, cached_at=cached_at))
