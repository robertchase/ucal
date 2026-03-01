"""Google Calendar API v3 client wrapper."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from ucal.logic import cache


def get_service(creds: Credentials):
    """Build and return a Google Calendar API service object.

    Each call creates a fresh service with its own HTTP transport,
    which is required for thread-safety when fetching calendars
    concurrently.  The discovery document is loaded from a bundled
    static file (no network I/O), so construction is fast.

    Args:
        creds: Authenticated Google credentials.

    Returns:
        A Google Calendar API service resource.
    """
    return build("calendar", "v3", credentials=creds)


def list_calendars(creds: Credentials) -> list[dict]:
    """List all calendars for the authenticated user.

    Args:
        creds: Authenticated Google credentials.

    Returns:
        List of raw calendarList entry dicts from the API.
    """
    service = get_service(creds)
    result = service.calendarList().list().execute()
    return result.get("items", [])


def list_events(
    creds: Credentials,
    calendar_id: str,
    time_min: datetime,
    time_max: datetime,
) -> list[dict]:
    """List events for a single calendar in a time range.

    Expands recurring events into individual instances and handles
    pagination internally.

    Args:
        creds: Authenticated Google credentials.
        calendar_id: The calendar ID to fetch events from.
        time_min: Start of the time range (inclusive).
        time_max: End of the time range (exclusive).

    Returns:
        List of raw event entry dicts from the API.
    """
    service = get_service(creds)
    events: list[dict] = []
    page_token: str | None = None

    while True:
        result = (
            service.events()
            .list(
                calendarId=calendar_id,
                timeMin=time_min.isoformat(),
                timeMax=time_max.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                pageToken=page_token,
            )
            .execute()
        )
        events.extend(result.get("items", []))
        page_token = result.get("nextPageToken")
        if not page_token:
            break

    return events


def _fetch_calendar_events(
    creds: Credentials,
    cal: dict,
    time_min: datetime,
    time_max: datetime,
) -> list[dict]:
    """Fetch events for a single calendar with metadata attached.

    Intended to be called concurrently via a thread pool.

    Args:
        creds: Authenticated Google credentials.
        cal: Raw calendarList entry dict.
        time_min: Start of the time range (inclusive).
        time_max: End of the time range (exclusive).

    Returns:
        List of event dicts enriched with calendar metadata.
    """
    cal_id = cal["id"]
    cal_name = cal.get("summary", "")
    cal_color = cal.get("backgroundColor", "#4285f4")

    events = list_events(creds, cal_id, time_min, time_max)
    for event in events:
        event["calendar_id"] = cal_id
        event["calendar_name"] = cal_name
        event["calendar_color"] = cal_color
    return events


def list_all_events(
    creds: Credentials,
    time_min: datetime,
    time_max: datetime,
) -> list[dict]:
    """List events across all selected calendars in a time range.

    Fetches the calendar list, filters to calendars the user has
    enabled (``selected`` in Google Calendar), then fetches events
    from each **concurrently** using a thread pool, attaching
    calendar metadata (name and color) to each event.

    Args:
        creds: Authenticated Google credentials.
        time_min: Start of the time range (inclusive).
        time_max: End of the time range (exclusive).

    Returns:
        Flat list of event dicts, each enriched with
        ``calendar_name`` and ``calendar_color`` keys.
    """
    calendars = [cal for cal in list_calendars(creds) if cal.get("selected") is True]
    if not calendars:
        return []

    all_events: list[dict] = []

    with ThreadPoolExecutor(max_workers=min(len(calendars), 10)) as pool:
        futures = {
            pool.submit(_fetch_calendar_events, creds, cal, time_min, time_max): cal[
                "id"
            ]
            for cal in calendars
        }
        for future in as_completed(futures):
            all_events.extend(future.result())

    return all_events


def list_all_events_cached(
    creds: Credentials,
    time_min: datetime,
    time_max: datetime,
    *,
    refresh: bool = False,
) -> tuple[list[dict], str]:
    """List events with file-backed caching.

    Returns cached results when available.  Pass ``refresh=True`` to
    bypass the cache and re-fetch from Google, updating the cache
    with fresh data.

    If the fetch fails (network error, API error, etc.) and cached
    data exists, the stale cached data is returned instead of raising.

    Args:
        creds: Authenticated Google credentials.
        time_min: Start of the time range (inclusive).
        time_max: End of the time range (exclusive).
        refresh: If ``True``, skip the cache and fetch from Google.

    Returns:
        A tuple of ``(events, cached_at)`` where *events* is the flat
        list of event dicts and *cached_at* is the ISO 8601 timestamp
        of when the data was cached.
    """
    key = cache.cache_key(time_min, time_max)

    if not refresh:
        hit = cache.get(key)
        if hit is not None:
            return hit.events, hit.cached_at

    try:
        events = list_all_events(creds, time_min, time_max)
    except Exception:
        hit = cache.get(key)
        if hit is not None:
            return hit.events, hit.cached_at
        raise

    cached_at = cache.put(key, events)
    return events, cached_at
