"""Transform Google Calendar API responses into frontend models."""

from dataclasses import asdict, dataclass


@dataclass
class CalendarInfo:
    """A calendar summary for the frontend."""

    id: str
    name: str
    color: str


@dataclass
class EventInfo:
    """A calendar event for the frontend.

    For timed events, ``start`` and ``end`` are ISO 8601 datetime strings.
    For all-day events, they are date strings (``YYYY-MM-DD``).
    """

    id: str
    title: str
    start: str
    end: str
    all_day: bool
    calendar_id: str
    calendar_name: str
    calendar_color: str


def to_dict(obj: CalendarInfo | EventInfo) -> dict:
    """Convert a dataclass instance to a dict.

    Args:
        obj: A CalendarInfo or EventInfo instance.

    Returns:
        A plain dict representation.
    """
    return asdict(obj)


def transform_calendars(raw_calendars: list[dict]) -> list[CalendarInfo]:
    """Transform raw Google calendarList entries into CalendarInfo models.

    Args:
        raw_calendars: List of dicts from the Google Calendar API
            ``calendarList.list()`` response.

    Returns:
        List of CalendarInfo models.
    """
    return [
        CalendarInfo(
            id=cal["id"],
            name=cal.get("summary", ""),
            color=cal.get("backgroundColor", "#4285f4"),
        )
        for cal in raw_calendars
    ]


def transform_events(raw_events: list[dict]) -> list[EventInfo]:
    """Transform raw Google event entries into EventInfo models.

    Handles both timed events (with ``dateTime``) and all-day events
    (with ``date``).

    Args:
        raw_events: List of event dicts from the Google Calendar API,
            enriched with ``calendar_id``, ``calendar_name``, and
            ``calendar_color`` by :func:`google_client.list_all_events`.

    Returns:
        List of EventInfo models.
    """
    results: list[EventInfo] = []
    for event in raw_events:
        start_info = event.get("start", {})
        end_info = event.get("end", {})

        all_day = "date" in start_info and "dateTime" not in start_info
        start = start_info.get("date") if all_day else start_info.get("dateTime", "")
        end = end_info.get("date") if all_day else end_info.get("dateTime", "")

        results.append(
            EventInfo(
                id=event.get("id", ""),
                title=event.get("summary", "(No title)"),
                start=start or "",
                end=end or "",
                all_day=all_day,
                calendar_id=event.get("calendar_id", ""),
                calendar_name=event.get("calendar_name", ""),
                calendar_color=event.get("calendar_color", "#4285f4"),
            )
        )
    return results
