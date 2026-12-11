"""Strict JSON errors for machine-readable CLI commands."""

import json
from typing import NoReturn

import typer
from typer.core import TyperCommand

try:
    from typer._click.exceptions import UsageError
except ModuleNotFoundError as error:
    if error.name != "typer._click":
        raise
    from click import UsageError


class StrictJSONCommand(TyperCommand):
    """Keep ``--json`` parse failures on the JSON error contract."""

    def make_context(self, info_name, args, parent=None, **extra):
        json_output = "--json" in args
        try:
            return super().make_context(info_name, args, parent=parent, **extra)
        except UsageError as error:
            if json_output:
                emit_json_error(error, exit_code=error.exit_code)
            raise


def emit_json_error(error: Exception, exit_code: int = 1) -> NoReturn:
    message = str(error).strip() or error.__class__.__name__
    typer.echo(json.dumps({"error": message}, ensure_ascii=False), err=True)
    raise typer.Exit(exit_code)
