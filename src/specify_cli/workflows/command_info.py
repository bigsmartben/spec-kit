"""Command handler for ``speckit workflow info``."""

from . import _commands as cli
from .engine import load_workflow_id, validate_workflow


@cli.workflow_app.command("info")
def workflow_info(workflow_id: str = cli.typer.Argument(..., help="Local workflow ID")):
    """Show a local workflow's details and step graph."""
    project_root = cli._require_specify_project()
    try:
        definition = load_workflow_id(project_root, workflow_id)
        errors = validate_workflow(definition)
        if errors:
            raise ValueError("; ".join(errors))
    except (OSError, ValueError) as exc:
        cli.err_console.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1) from exc

    safe = cli._escape_markup
    cli.console.print(f"\n[bold cyan]{safe(str(definition.name))}[/bold cyan] ({safe(definition.id)})")
    cli.console.print(f"  Version:     {safe(str(definition.version))}")
    if definition.author:
        cli.console.print(f"  Author:      {safe(str(definition.author))}")
    if definition.description:
        cli.console.print(f"  Description: {safe(str(definition.description))}")
    if definition.inputs:
        cli.console.print("\n  [bold]Inputs:[/bold]")
        for name, spec in definition.inputs.items():
            required = "required" if spec.get("required") else "optional"
            cli.console.print(f"    {safe(str(name))} ({safe(str(spec.get('type', 'string')))}) - {required}")

    cli.console.print(f"\n  [bold]Steps ({len(definition.steps)}):[/bold]")
    for step in definition.steps:
        cli.console.print(f"    {safe(step['id'])} \\[{safe(step.get('type', 'command'))}]")
