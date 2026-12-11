"""Shared resume flow for ``workflow resume`` and ``workflow complete``."""

from __future__ import annotations

from typing import Any

from . import _commands as cli


def resume_run(
    run_id: str,
    input_values: list[str] | None,
    *,
    json_output: bool,
    outcome: dict[str, Any] | None = None,
) -> None:
    """Resume *run_id*, optionally settling its pending request, and report."""
    from .engine import RunState, WorkflowEngine

    project_root = cli._require_specify_project()
    engine = WorkflowEngine(project_root, allow_gate_prompt=not json_output)
    if not json_output:
        # Escape the literal bracket (\[) so Rich renders `[<step id>]` instead
        # of parsing it as a style tag named after the step id -- which it
        # silently swallows (losing the only identifying content on the line),
        # applies as formatting when the id happens to be a real style such as
        # `bold`, or raises MarkupError when the id forms a closing tag (`/`),
        # failing the whole run. Escape the interpolated values too, since both
        # come from workflow YAML. Mirrors the `\[<type>]` step-graph precedent
        # in workflow_info below.
        engine.on_step_start = lambda sid, label: cli.console.print(
            f"  \u25b8 \\[{cli._escape_markup(str(sid))}] "
            f"{cli._escape_markup(str(label))} \u2026"
        )

    inputs = cli._parse_input_values(input_values, json_output=json_output)
    err = cli._error_console(json_output)

    try:
        pre_state = RunState.load(run_id, project_root)
    except FileNotFoundError:
        err.print(f"[red]Error:[/red] Run not found: {cli._escape_markup(run_id)}")
        raise cli.typer.Exit(1)
    except ValueError as exc:
        err.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1)
    except OSError as exc:
        err.print(f"[red]Resume failed:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1)

    if outcome is not None:
        from .handoff import HandoffError, check_outcome

        try:
            check_outcome(pre_state, outcome)
        except HandoffError as exc:
            err.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
            raise cli.typer.Exit(1)

    try:
        with cli._stdout_to_stderr_when(json_output):
            if outcome is None:
                state = engine.resume(run_id, inputs or None)
            else:
                state = engine.resume(run_id, inputs or None, outcome=outcome)
    except OSError as exc:
        cli._fail_workflow_execution(
            exc, json_output=json_output, state=engine._execution_state.get(), resume=True,
        )
    except ValueError as exc:
        cli._fail_recorded_run(
            exc, json_output=json_output, state=engine._execution_state.get(), resume=True,
        )
        err.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1)
    except Exception as exc:
        cli._fail_recorded_run(
            exc, json_output=json_output, state=engine._execution_state.get(), resume=True,
        )
        err.print(f"[red]Resume failed:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1)

    if json_output:
        cli._emit_workflow_json(cli._workflow_run_payload(state))
        raise cli.typer.Exit(cli._run_outcome_exit_code(state.status.value))

    status_colors = {
        "completed": "green",
        "paused": "yellow",
        "failed": "red",
        "aborted": "red",
    }
    color = status_colors.get(state.status.value, "white")
    cli.console.print(f"\n[{color}]Status: {state.status.value}[/{color}]")

    err_msg = cli._failed_step_error(state)
    if err_msg:
        cli.console.print(f"[red]Error:[/red] {cli._escape_markup(err_msg)}")
    print_pending_request(state)

    raise cli.typer.Exit(cli._run_outcome_exit_code(state.status.value))


def print_pending_request(state: Any) -> bool:
    """Print the run's pending step request and how to settle it."""
    from .handoff import pending_request

    request = pending_request(state)
    if request is None:
        return False
    work = request.get("skill") if request.get("kind") == "command" else "prompt"
    cli.console.print(
        f"\nPending step request [cyan]{cli._escape_markup(request['request_id'])}[/cyan] "
        f"for step [cyan]{cli._escape_markup(str(request.get('step_id')))}[/cyan] "
        f"({cli._escape_markup(str(work))})."
    )
    cli.console.print(
        "Record the result with: [cyan]workflow complete "
        f"{cli._escape_markup(state.run_id)} --request "
        f"{cli._escape_markup(request['request_id'])} --status completed|failed[/cyan]"
    )
    return True
