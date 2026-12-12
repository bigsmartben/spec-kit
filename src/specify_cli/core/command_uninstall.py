"""Implementation of ``speckit core uninstall``."""

from __future__ import annotations

from pathlib import Path

import typer

from ._commands import console, core_app, emit_json, fail, project_directory
from .install import CoreInstallError, core_uninstall


@core_app.command("uninstall")
def uninstall(
    path: Path | None = typer.Argument(
        None, help="Project directory (defaults to the current directory)."
    ),
    force: bool = typer.Option(
        False, "--force", help="Also remove user-modified managed files."
    ),
    json_output: bool = typer.Option(False, "--json", help="Emit a JSON result."),
) -> None:
    """Remove Core-managed files; memory, specs, and workflow runs are kept."""
    try:
        result = core_uninstall(project_directory(path), force=force)
    except CoreInstallError as exc:
        fail(str(exc), json_output=json_output)

    if json_output:
        emit_json(
            {
                "ok": True,
                "project": str(result.project_root),
                "removed": result.removed,
                "preserved": result.preserved,
            }
        )
        return
    console.print(f"Removed {len(result.removed)} Core file(s) from {result.project_root}")
    if result.preserved:
        console.print("[yellow]Kept user-modified files (use --force to remove):[/yellow]")
        for item in result.preserved:
            console.print(f"  {item}", markup=False)
