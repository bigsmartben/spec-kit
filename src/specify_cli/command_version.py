"""CLI adapter for ``speckit version``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from ._assets import get_speckit_version
from ._json_cli import emit_json_error
from ._project import ProjectResolutionError, _resolve_init_dir_override_unrendered
from .core.install import CoreInstallError, read_core_state
from .core.source import SourceResolutionError, read_direct_url, source_from_direct_url, validate_source


def version(
    json_output: Annotated[bool, typer.Option("--json", help="Emit a JSON result.")] = False,
) -> None:
    """Report the Core version and pinned engine source."""
    cli_version = get_speckit_version()
    source = source_from_direct_url(read_direct_url())
    if source is None:
        try:
            root = _resolve_init_dir_override_unrendered() or Path.cwd()
            state = read_core_state(root)
            if state is not None:
                recorded_source = state.get("source")
                if not isinstance(recorded_source, str):
                    raise SourceResolutionError("Core state does not record a valid source.")
                source = validate_source(recorded_source)
        except (CoreInstallError, ProjectResolutionError, SourceResolutionError) as error:
            if json_output:
                emit_json_error(error)
            typer.echo(f"Error: {error}", err=True)
            raise typer.Exit(1) from error

    if json_output:
        typer.echo(json.dumps({"cli_version": cli_version, "source": source}))
    else:
        typer.echo(f"Spec Kit Core {cli_version}")
        typer.echo(f"Engine source: {source if source is not None else 'not recorded'}")


def register(app: typer.Typer) -> None:
    app.command()(version)
