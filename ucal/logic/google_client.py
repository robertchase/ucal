"""Google Calendar API v3 client wrapper."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

# Cache the service object so we don't re-fetch the discovery document
# on every API call.  Keyed by credential token to handle re-auth.
_service_cache: dict[str, object] = {}


def get_service(creds: Credentials):
    """Build and return a Google Calendar API service object.

    Caches the service keyed by the credential token so the discovery
    document is fetched only once per credential lifetime.

    Args:
        creds: Authenticated Google credentials.

    Returns:
        A Google Calendar API service resource.
    """
    key = creds.token or ""
    if key not in _service_cache:
        _service_cache.clear()  # only keep one service at a time
        _service_cache[key] = build("calendar", "v3", credentials=creds)
    return _service_cache[key]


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
    """List events across all calendars in a time range.

    Fetches the calendar list, then events from each calendar
    **concurrently** using a thread pool, attaching calendar
    metadata (name and color) to each event.

    Args:
        creds: Authenticated Google credentials.
        time_min: Start of the time range (inclusive).
        time_max: End of the time range (exclusive).

    Returns:
        Flat list of event dicts, each enriched with
        ``calendar_name`` and ``calendar_color`` keys.
    """
    calendars = list_calendars(creds)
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
