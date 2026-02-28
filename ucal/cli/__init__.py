"""CLI entry point for ucal.

Run via: ``uv run -m ucal.cli``
"""

import click

from ucal.cli.serve import serve


@click.group()
def commands() -> None:
    """ucal - self-hosted Google Calendar web frontend."""


commands.add_command(serve)


def main() -> None:
    """Entry point for ``python -m ucal.cli``."""
    commands()
