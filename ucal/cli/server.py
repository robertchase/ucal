"""Server subcommand: starts the FastAPI web server."""

import click


@click.command()
@click.option("--host", default=None, help="Override bind host.")
@click.option("-p", "--port", default=None, type=int, help="Override bind port.")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development.")
@click.option(
    "-o", "--open", "open_browser", is_flag=True, help="Open in default browser."
)
@click.option("-r", "--refresh", is_flag=True, help="Refresh cache before starting.")
def server(
    host: str | None, port: int | None, reload: bool, open_browser: bool, refresh: bool
) -> None:
    """Start the ucal web server."""
    import uvicorn

    from ucal import config as CONFIG

    if refresh:
        from datetime import datetime, timedelta

        from ucal.logic.auth import get_credentials
        from ucal.logic.google_client import list_all_events_cached

        creds = get_credentials()
        if creds is None:
            raise click.ClickException(
                "Not authenticated. Start the server and sign in first."
            )

        now = datetime.now().astimezone()
        weekday = now.weekday()
        monday = (now - timedelta(days=weekday)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        week_end = monday + timedelta(days=7)
        raw, _cached_at = list_all_events_cached(creds, monday, week_end, refresh=True)
        click.echo(f"Cache refreshed: {len(raw)} events.")

    final_host = host or CONFIG.host
    final_port = port or CONFIG.port

    if open_browser:
        import threading
        import webbrowser

        url = f"http://{final_host}:{final_port}"
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()

    uvicorn.run(
        "ucal.api:create_app",
        factory=True,
        host=final_host,
        port=final_port,
        reload=reload,
    )
