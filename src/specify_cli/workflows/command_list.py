"""Command handler for ``speckit workflow list``."""

from . import _commands as cli
from ._operation_list import list_workflows


@cli.workflow_app.command("list")
def workflow_list():
    """List local workflows in this project."""
    project_root = cli._require_specify_project()
    try:
        definitions, warnings = list_workflows(project_root)
    except (OSError, ValueError) as exc:
        cli.err_console.print(f"[red]Error:[/red] {cli._escape_markup(str(exc))}")
        raise cli.typer.Exit(1) from exc
    for warning in warnings:
        cli.err_console.print(f"[yellow]Warning:[/yellow] {cli._escape_markup(warning)}")
    if not definitions:
        cli.console.print("[yellow]No local workflows. Run speckit-init to install Core.[/yellow]")
        return
    cli.console.print("[bold cyan]Local Workflows:[/bold cyan]")
    for definition in definitions:
        name = cli._escape_markup(str(definition.name))
        workflow_id = cli._escape_markup(definition.id)
        version = cli._escape_markup(str(definition.version))
        cli.console.print(f"  [bold]{name}[/bold] ({workflow_id}) v{version}")
