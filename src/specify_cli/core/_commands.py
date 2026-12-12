"""Shared infrastructure and registration for ``speckit core`` commands.

Command handlers live in ``command_*.py`` modules. Installation behavior lives
in the Typer-free :mod:`specify_cli.core.install` module, following
``design/cli.md``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich.console import Console

core_app = typer.Typer(
    name="core",
    help="Install, inspect, and remove Spec Kit Core in a project.",
    no_args_is_help=True,
)

console = Console(highlight=False)
err_console = Console(stderr=True, highlight=False)


def project_directory(path: Path | None) -> Path:
    """Return the target project directory (explicit, ``SPECIFY_INIT_DIR``, or cwd)."""
    if path is not None:
        return path.expanduser().absolute()
    base = Path.cwd()
    override = os.environ.get("SPECIFY_INIT_DIR", "")
    return (base / override).absolute() if override else base


def emit_json(payload: dict[str, Any]) -> None:
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


def fail(message: str, *, json_output: bool, code: int = 1) -> NoReturn:
    if json_output:
        emit_json({"ok": False, "error": message})
    else:
        err_console.print(f"[red]Error:[/red] {message}", markup=True)
    raise typer.Exit(code)


def register(app: typer.Typer) -> None:
    """Attach the core command group to the root Typer app."""
    # isort: off
    from . import command_install  # noqa: F401 - registers handler via decorator
    from . import command_status  # noqa: F401 - registers handler via decorator
    from . import command_uninstall  # noqa: F401 - registers handler via decorator
    # isort: on

    app.add_typer(core_app, name="core")
