"""Implementation of ``speckit core install``."""

from __future__ import annotations

from pathlib import Path

import typer

from ._commands import console, core_app, emit_json, fail, project_directory
from .install import CoreInstallError, core_install
from .render import SCRIPT_TYPES, default_script_type
from .source import SourceResolutionError, resolve_pinned_source


@core_app.command("install")
def install(
    path: Path | None = typer.Argument(
        None, help="Project directory (defaults to the current directory)."
    ),
    script: str | None = typer.Option(
        None,
        "--script",
        help=f"Script variant to install: {', '.join(SCRIPT_TYPES)} (default: ps on Windows, sh elsewhere).",
    ),
    source: str | None = typer.Option(
        None,
        "--source",
        help="Pinned engine source recorded in .specify/core.json (default: this engine's install source).",
    ),
    force: bool = typer.Option(
        False, "--force", help="Overwrite user-modified or unmanaged files."
    ),
    json_output: bool = typer.Option(False, "--json", help="Emit a JSON result."),
) -> None:
    """Install or refresh Core assets and Skills under .specify/."""
    script_type = script or default_script_type()
    if script_type not in SCRIPT_TYPES:
        fail(
            f"Unknown script type {script_type!r}; expected one of {', '.join(SCRIPT_TYPES)}.",
            json_output=json_output,
            code=2,
        )
    try:
        pinned = resolve_pinned_source(source)
        result = core_install(
            project_directory(path), source=pinned, script_type=script_type, force=force
        )
    except (SourceResolutionError, CoreInstallError) as exc:
        fail(str(exc), json_output=json_output)

    if json_output:
        emit_json(
            {
                "ok": True,
                "project": str(result.project_root),
                "source": result.source,
                "version": result.version,
                "script": result.script_type,
                "written": result.written,
                "unchanged": result.unchanged,
                "preserved": result.preserved,
                "skipped": result.skipped,
                "removed": result.removed,
                "stale_preserved": result.stale_preserved,
                "constitution_created": result.constitution_created,
            }
        )
        return

    console.print(f"[green]Spec Kit Core {result.version} installed[/green] in {result.project_root}")
    console.print(f"Engine source: {result.source}")
    console.print(
        f"written {len(result.written)}, unchanged {len(result.unchanged)}, "
        f"removed {len(result.removed)}"
    )
    for label, items in (
        ("Preserved user-modified files (use --force to overwrite)", result.preserved),
        ("Skipped unmanaged or unsafe paths", result.skipped),
        ("Kept modified files no longer shipped", result.stale_preserved),
    ):
        if items:
            console.print(f"[yellow]{label}:[/yellow]")
            for item in items:
                console.print(f"  {item}", markup=False)
