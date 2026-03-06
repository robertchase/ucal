"""Calendar and event API routes."""

from datetime import datetime

from meander import HTTPException, Response

from ucal.logic import auth, cache, google_client, transforms
from ucal.logic.transforms import to_dict


def _require_creds():
    """Require valid Google credentials.

    Returns:
        Valid Google credentials.

    Raises:
        HTTPException: 401 if no valid credentials are available.
    """
    creds = auth.get_credentials()
    if creds is None:
        raise HTTPException(401, "Unauthorized", "Not authenticated")
    return creds


def list_calendars():
    """List all calendars for the authenticated user."""
    creds = _require_creds()
    raw = google_client.list_calendars(creds)
    cals = transforms.transform_calendars(raw)
    return [to_dict(c) for c in cals]


def list_events(start: str, end: str, refresh: bool = False):
    """List events across all calendars in a time range.

    Returns events as JSON with an ``X-Cached-At`` header indicating
    when the data was cached.

    Args:
        start: ISO 8601 datetime string for range start.
        end: ISO 8601 datetime string for range end.
        refresh: When true, skip the cache and fetch fresh data.
    """
    creds = _require_creds()

    try:
        time_min = datetime.fromisoformat(start)
        time_max = datetime.fromisoformat(end)
    except ValueError as exc:
        raise HTTPException(
            400, "Bad Request", f"Invalid datetime format: {exc}"
        ) from exc

    raw, cached_at = google_client.list_all_events_cached(
        creds, time_min, time_max, refresh=refresh
    )
    events = transforms.transform_events(raw)
    body = [to_dict(e) for e in events]
    return Response(
        content=body,
        headers={"X-Cached-At": cached_at},
    )


def clear_cache():
    """Clear the entire event cache.

    Requires authentication to prevent unauthenticated cache clearing.
    """
    _require_creds()
    cache.clear()
    return {"status": "cleared"}
