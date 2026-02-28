"""Calendar and event API routes."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from google.oauth2.credentials import Credentials

from ucal.logic import auth, cache, google_client, transforms

router = APIRouter(prefix="/api", tags=["api"])


def _require_creds() -> Credentials:
    """Dependency: require valid Google credentials.

    Raises:
        HTTPException: 401 if no valid credentials are available.
    """
    creds = auth.get_credentials()
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return creds


@router.get("/calendars")
async def list_calendars(
    creds: Credentials = Depends(_require_creds),
) -> list[transforms.CalendarInfo]:
    """List all calendars for the authenticated user."""
    raw = google_client.list_calendars(creds)
    return transforms.transform_calendars(raw)


@router.get("/events")
async def list_events(
    start: str = Query(..., description="ISO 8601 start datetime"),
    end: str = Query(..., description="ISO 8601 end datetime"),
    refresh: bool = Query(False, description="Bypass cache and refetch from Google"),
    creds: Credentials = Depends(_require_creds),
) -> JSONResponse:
    """List events across all calendars in a time range.

    Returns events as JSON with an ``X-Cached-At`` header indicating
    when the data was cached.

    Args:
        start: ISO 8601 datetime string for range start.
        end: ISO 8601 datetime string for range end.
        refresh: When true, skip the cache and fetch fresh data.
    """
    try:
        time_min = datetime.fromisoformat(start)
        time_max = datetime.fromisoformat(end)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid datetime format: {exc}"
        ) from exc

    raw, cached_at = google_client.list_all_events_cached(
        creds, time_min, time_max, refresh=refresh
    )
    events = transforms.transform_events(raw)
    body = [e.model_dump() for e in events]
    return JSONResponse(content=body, headers={"X-Cached-At": cached_at})


@router.post("/cache/clear")
async def clear_cache(
    _creds: Credentials = Depends(_require_creds),
) -> dict[str, str]:
    """Clear the entire event cache.

    Requires authentication to prevent unauthenticated cache clearing.
    """
    cache.clear()
    return {"status": "cleared"}
