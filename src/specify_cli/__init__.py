"""Spec Kit Core CLI, invoked on demand through uvx."""

import typer

from . import command_check, command_version
from ._assets import get_speckit_version
from .core._commands import register as register_core
from .workflows._commands import register as register_workflow

app = typer.Typer(
    name="speckit",
    help="Install and run the Spec Kit Core workflow.",
    add_completion=False,
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"speckit {get_speckit_version()}")
        raise typer.Exit()


@app.callback()
def callback(
    version: bool = typer.Option(
        False, "--version", "-V", callback=_version_callback, is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """Spec Kit Core."""


command_check.register(app)
command_version.register(app)
register_core(app)
register_workflow(app)


def main() -> None:
    app()
