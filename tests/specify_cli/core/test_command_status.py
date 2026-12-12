"""Tests for ``speckit core status``."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from specify_cli import app
from specify_cli.core.install import core_install

SOURCE = "git+https://github.com/bigsmartben/spec-kit@0123456789abcdef"


def test_status_reports_installed_core(tmp_path: Path) -> None:
    core_install(tmp_path, source=SOURCE, script_type="sh")
    (tmp_path / ".specify" / "skills" / "speckit-tasks" / "SKILL.md").write_text("x")

    result = CliRunner().invoke(app, ["core", "status", str(tmp_path), "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["installed"] is True
    assert payload["source"] == SOURCE
    assert payload["modified"] == [".specify/skills/speckit-tasks/SKILL.md"]


def test_status_fails_when_not_installed(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["core", "status", str(tmp_path), "--json"])

    assert result.exit_code == 1
    assert json.loads(result.stdout)["installed"] is False
