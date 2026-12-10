"""Command handler for ``specify workflow next``."""

from __future__ import annotations

from typing import Any

from . import _commands as cli


def next_action(state: Any) -> dict[str, Any]:
    """What a Harness must do next to advance *state*."""
    from .handoff import pending_request

    status = state.status.value
    action: dict[str, Any] = {"run_id": state.run_id, "status": status}
    request = pending_request(state)
    gate = cli._gate_outcome(state) if status == "paused" else None
    if request is not None:
        action.update(type="request", request=request)
    elif gate is not None:
        action.update(type="gate", gate=gate)
    elif status in ("paused", "failed"):
        action["type"] = "resume"
        error = cli._failed_step_error(state)
        if error is not None:
            action["error"] = error
    elif status == "completed":
        action["type"] = "done"
    else:
        action["type"] = "none"
        error = cli._failed_step_error(state)
        if error is not None:
            action["error"] = error
    return action


@cli.workflow_app.command("next")
def workflow_next(
    run_id: str = cli.typer.Argument(..., help="Run ID to inspect"),
    json_output: bool = cli.typer.Option(
        False,
        "--json",
        help="Emit the next action as a single JSON object instead of formatted text.",
    ),
):
    """Show the next action needed to advance a workflow run."""
    project_root = cli._require_specify_project(load_integrations=False)
    err = cli._error_console(json_output)
    try:
        state = cli._load_run_state(run_id, project_root)
    except ValueError as exc:
        err.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1)

    action = next_action(state)
    if json_output:
        cli._emit_workflow_json(action)
        return

    kind = action["type"]
    rid = cli._escape_markup(state.run_id)
    if kind == "request":
        from ._command_resume_flow import print_pending_request

        print_pending_request(state)
        request = action["request"]
        if request.get("kind") == "prompt":
            cli.console.print(f"\n{cli._escape_markup(str(request.get('prompt', '')))}")
        elif request.get("args"):
            cli.console.print(f"Arguments: {cli._escape_markup(str(request['args']))}")
    elif kind == "gate":
        gate = action["gate"]
        cli.console.print(
            f"Run {rid} is waiting at gate "
            f"[cyan]{cli._escape_markup(str(gate['step_id']))}[/cyan]: "
            f"{cli._escape_markup(str(gate.get('message') or ''))}"
        )
        if gate.get("options"):
            options = ", ".join(cli._escape_markup(o) for o in gate["options"])
            cli.console.print(f"Options: {options}")
        cli.console.print(
            f"Decide with: [cyan]workflow resume {rid} --input <name>=<choice>[/cyan]"
        )
    elif kind == "resume":
        if action.get("error"):
            cli.console.print(f"[red]Error:[/red] {cli._escape_markup(action['error'])}")
        cli.console.print(f"Continue with: [cyan]workflow resume {rid}[/cyan]")
    elif kind == "done":
        cli.console.print(f"Run {rid} is completed.")
    else:
        cli.console.print(f"Run {rid} is {cli._escape_markup(action['status'])}.")
