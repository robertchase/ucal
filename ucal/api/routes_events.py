"""Calendar and event API routes."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from google.oauth2.credentials import Credentials

from ucal.logic import auth, google_client, transforms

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
    creds: Credentials = Depends(_require_creds),
) -> list[transforms.EventInfo]:
    """List events across all calendars in a time range.

    Args:
        start: ISO 8601 datetime string for range start.
        end: ISO 8601 datetime string for range end.
    """
    try:
        time_min = datetime.fromisoformat(start)
        time_max = datetime.fromisoformat(end)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid datetime format: {exc}"
        ) from exc

    raw = google_client.list_all_events(creds, time_min, time_max)
    return transforms.transform_events(raw)
