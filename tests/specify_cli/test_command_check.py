"""Test the platform tools checked by the Core CLI."""

from typer.testing import CliRunner

from specify_cli import app, command_check
from specify_cli.core.render import default_python_interpreter


def test_check_checks_only_core_tools_and_selected_runtime(monkeypatch):
    seen = []

    def which(name):
        seen.append(name)
        return name

    monkeypatch.setattr(command_check.shutil, "which", which)

    result = CliRunner().invoke(app, ["check", "--script", "py"])

    assert result.exit_code == 0, result.output
    assert seen == ["uv", "uvx", "git", default_python_interpreter()]


def test_check_reports_missing_runtime(monkeypatch):
    monkeypatch.setattr(command_check.shutil, "which", lambda name: name if name != "bash" else None)

    result = CliRunner().invoke(app, ["check", "--script", "sh"])

    assert result.exit_code == 1
    assert "Missing Core prerequisites: bash" in result.stderr
