"""Command handler for ``speckit workflow complete``."""

from __future__ import annotations

from pathlib import Path

from . import _commands as cli
from ._command_resume_flow import resume_run


@cli.workflow_app.command("complete")
def workflow_complete(
    run_id: str = cli.typer.Argument(..., help="Run ID with a pending step request"),
    request_id: str = cli.typer.Option(
        ..., "--request", help="ID of the pending step request this result settles"
    ),
    status: str = cli.typer.Option(
        ..., "--status", help="Outcome of the requested work: completed or failed"
    ),
    output_file: Path | None = cli.typer.Option(
        None,
        "--output-file",
        help="UTF-8 file whose text becomes the step's output (max 1 MiB).",
    ),
    evidence: list[str] | None = cli.typer.Option(
        None, "--evidence", help="Path to an artifact the work produced (repeatable)."
    ),
    error: str | None = cli.typer.Option(
        None, "--error", help="Failure description for --status failed."
    ),
    json_output: bool = cli.typer.Option(
        False,
        "--json",
        help="Emit the continued run's outcome as a single JSON object.",
    ),
):
    """Record a Harness result for a pending step request and continue the run."""
    from .handoff import HandoffError, build_outcome, read_output_file

    err = cli._error_console(json_output)
    try:
        output = read_output_file(output_file) if output_file is not None else None
        outcome = build_outcome(
            request_id, status, output=output, evidence=evidence or (), error=error
        )
    except HandoffError as exc:
        err.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1)
    resume_run(run_id, None, json_output=json_output, outcome=outcome)
