"""Meander application setup."""

import mimetypes
from pathlib import Path

from meander import HTTPException, Request, Response
from meander.server import Server

from ucal.api.routes_auth import auth_status, callback, login
from ucal.api.routes_events import clear_cache, list_calendars, list_events

STATIC_DIR = Path(__file__).parent.parent / "static"


def serve_static(request: Request):
    """Serve static files from the ucal/static directory.

    Falls back to index.html for the root path.
    """
    resource = request.http_resource.lstrip("/")
    if not resource:
        resource = "index.html"

    path = STATIC_DIR / resource
    if not path.is_file():
        raise HTTPException(404, "Not Found")

    content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    content = path.read_text(encoding="utf-8")
    return Response(content=content, content_type=content_type)


def create_server(host: str, port: int) -> Server:
    """Create and configure a meander Server with all routes.

    Args:
        host: Bind host address.
        port: Bind port number.

    Returns:
        A configured Server ready to start.
    """
    server = Server(port=port)

    # Auth routes
    server.add_route("/auth/login", login)
    server.add_route("/auth/callback", callback)
    server.add_route("/auth/status", auth_status)

    # API routes
    server.add_route("/api/calendars", list_calendars)
    server.add_route("/api/events", list_events)
    server.add_route("/api/cache/clear", clear_cache, method="POST")

    # Static files (catch-all, must be last)
    server.add_route("/.*", serve_static)

    return server
