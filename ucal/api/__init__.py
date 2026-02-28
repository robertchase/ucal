"""FastAPI application factory."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from ucal.api.routes_auth import router as auth_router
from ucal.api.routes_events import router as events_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(title="ucal", version="0.1.0")

    app.include_router(auth_router)
    app.include_router(events_router)

    # Mount static files last so API/auth routes take precedence
    static_dir = Path(__file__).parent.parent / "static"
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

    return app
