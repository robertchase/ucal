"""CLI entry point for ucal.

Run via: ``uv run -m ucal.cli``
"""

import click

from ucal.cli.cache_cmd import cache_group
from ucal.cli.day import day
from ucal.cli.server import server
from ucal.cli.week import week


@click.group(invoke_without_command=True)
@click.pass_context
def commands(ctx: click.Context) -> None:
    """ucal - Google Calendar in your terminal."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(day)


commands.add_command(server)
commands.add_command(day)
commands.add_command(week)
commands.add_command(cache_group)


def main() -> None:
    """Entry point for ``python -m ucal.cli``."""
    commands()
