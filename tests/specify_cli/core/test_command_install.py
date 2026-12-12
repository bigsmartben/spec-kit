"""Tests for ``speckit core install``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from specify_cli import app
from specify_cli.core import source as source_module

SOURCE = "git+https://github.com/bigsmartben/spec-kit@0123456789abcdef"


def test_install_json_result(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["core", "install", str(tmp_path), "--script", "sh", "--source", SOURCE, "--json"]
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["source"] == SOURCE
    assert payload["script"] == "sh"
    assert ".specify/skills/speckit-tasks/SKILL.md" in payload["written"]


def test_install_defaults_to_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SPECIFY_INIT_DIR", raising=False)

    result = CliRunner().invoke(app, ["core", "install", "--source", SOURCE])

    assert result.exit_code == 0, result.output
    assert (tmp_path / ".specify" / "core.json").is_file()


def test_install_without_resolvable_source_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(source_module, "read_direct_url", lambda: None)

    result = CliRunner().invoke(app, ["core", "install", str(tmp_path), "--json"])

    assert result.exit_code == 1
    assert "--source" in json.loads(result.stdout)["error"]
    assert not (tmp_path / ".specify").exists()


def test_install_rejects_unknown_script(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["core", "install", str(tmp_path), "--script", "bat", "--source", SOURCE]
    )

    assert result.exit_code == 2
    assert not (tmp_path / ".specify").exists()
