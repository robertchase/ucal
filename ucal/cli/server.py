"""Server subcommand: starts the meander web server."""

import click


@click.command("browse")
@click.option("--host", default=None, help="Override bind host.")
@click.option("-p", "--port", default=None, type=int, help="Override bind port.")
@click.option(
    "--no-open", "no_open", is_flag=True, help="Don't open the default browser."
)
@click.option("-r", "--refresh", is_flag=True, help="Refresh cache before starting.")
def browse(host: str | None, port: int | None, no_open: bool, refresh: bool) -> None:
    """Start the ucal web server and open in browser."""
    import asyncio

    from ucal import config as CONFIG
    from ucal.api import create_server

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

    if not no_open:
        import threading
        import webbrowser

        url = f"http://{final_host}:{final_port}"
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()

    srv = create_server(final_host, final_port)
    click.echo(f"Serving on http://{final_host}:{final_port}")
    asyncio.run(srv.start())
