"""Implementation of ``speckit core status``."""

from __future__ import annotations

from pathlib import Path

import typer

from ._commands import console, core_app, emit_json, fail, project_directory
from .install import CoreInstallError, core_status


@core_app.command("status")
def status(
    path: Path | None = typer.Argument(
        None, help="Project directory (defaults to the current directory)."
    ),
    json_output: bool = typer.Option(False, "--json", help="Emit a JSON result."),
) -> None:
    """Report whether Core is installed and which managed files changed."""
    try:
        result = core_status(project_directory(path))
    except CoreInstallError as exc:
        fail(str(exc), json_output=json_output)

    if json_output:
        emit_json(
            {
                "ok": True,
                "project": str(result.project_root),
                "installed": result.installed,
                "source": result.source,
                "version": result.version,
                "script": result.script_type,
                "tracked": result.tracked,
                "modified": result.modified,
                "missing": result.missing,
            }
        )
    elif not result.installed:
        console.print(f"Spec Kit Core is not installed in {result.project_root}")
    else:
        console.print(f"Spec Kit Core {result.version} ({result.script_type}) in {result.project_root}")
        console.print(f"Engine source: {result.source}", markup=False)
        console.print(f"Managed files: {result.tracked}")
        for label, items in (("Modified", result.modified), ("Missing", result.missing)):
            if items:
                console.print(f"[yellow]{label}:[/yellow]")
                for item in items:
                    console.print(f"  {item}", markup=False)
    if not result.installed:
        raise typer.Exit(1)
