"""Server subcommand: starts the FastAPI web server."""

import click


@click.command()
@click.option("--host", default=None, help="Override bind host.")
@click.option("--port", default=None, type=int, help="Override bind port.")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development.")
def server(host: str | None, port: int | None, reload: bool) -> None:
    """Start the ucal web server."""
    import uvicorn

    from ucal import config as CONFIG

    uvicorn.run(
        "ucal.api:create_app",
        factory=True,
        host=host or CONFIG.host,
        port=port or CONFIG.port,
        reload=reload,
    )
