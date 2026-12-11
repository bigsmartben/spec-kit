"""CLI adapter for ``speckit check``."""

from __future__ import annotations

import os
import shutil
from typing import Annotated

import typer

from .core.render import SCRIPT_TYPES, default_python_interpreter, default_script_type


def check(
    script: Annotated[str | None, typer.Option(help="Script variant: ps, sh, or py.")] = None,
) -> None:
    """Check uv, uvx, Git, and the selected project script runtime."""
    selected = script if script is not None else default_script_type()
    if selected not in SCRIPT_TYPES:
        raise typer.BadParameter("expected ps, sh, or py", param_hint="--script")

    required = ["uv", "uvx", "git"]
    if selected == "sh":
        required.append("bash")
    elif selected == "ps":
        required.append("powershell" if os.name == "nt" else "pwsh")
    else:
        required.append(default_python_interpreter())

    missing = [tool for tool in required if shutil.which(tool) is None]
    if missing:
        typer.echo(f"Missing Core prerequisites: {', '.join(missing)}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Spec Kit Core prerequisites are available (script: {selected}).")


def register(app: typer.Typer) -> None:
    app.command()(check)
