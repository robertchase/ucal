"""Cache subcommand group: manage the event cache."""

from datetime import datetime, timedelta

import click

from ucal.logic import cache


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


@click.group("cache")
def cache_group() -> None:
    """Manage the event cache."""


@cache_group.command("clear")
def cache_clear() -> None:
    """Remove all cached data."""
    cache.clear()
    click.echo("Cache cleared.")


@cache_group.command("refresh")
def cache_refresh() -> None:
    """Fetch current week from Google and update cache."""
    from ucal.logic.auth import get_credentials
    from ucal.logic.google_client import list_all_events_cached

    creds = get_credentials()
    if creds is None:
        raise click.ClickException(
            "Not authenticated. Start the server and sign in first: "
            "uv run -m ucal.cli server"
        )

    now = datetime.now().astimezone()
    week_start = _monday_of(now)
    week_end = week_start + timedelta(days=7)

    raw, _cached_at = list_all_events_cached(creds, week_start, week_end, refresh=True)
    click.echo(f"Cache refreshed: {len(raw)} events fetched.")
