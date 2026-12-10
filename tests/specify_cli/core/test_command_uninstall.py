"""Tests for ``speckit core uninstall``."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from specify_cli import app
from specify_cli.core.install import core_install

SOURCE = "git+https://github.com/bigsmartben/spec-kit@0123456789abcdef"


def test_uninstall_removes_core_files(tmp_path: Path) -> None:
    core_install(tmp_path, source=SOURCE, script_type="sh")

    result = CliRunner().invoke(app, ["core", "uninstall", str(tmp_path), "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert ".specify/core.json" in payload["removed"]
    assert payload["preserved"] == []
    assert not (tmp_path / ".specify" / "skills").exists()


def test_uninstall_fails_when_not_installed(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["core", "uninstall", str(tmp_path), "--json"])

    assert result.exit_code == 1
    assert "not installed" in json.loads(result.stdout)["error"]
