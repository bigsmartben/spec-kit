"""Core version reports sources without inventing a pin."""

import json

from typer.testing import CliRunner

from specify_cli import app, command_version


def test_version_only_uses_reproducible_distribution_source(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(command_version, "read_direct_url", lambda: {"url": "file:///src"})

    result = CliRunner().invoke(app, ["version", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["source"] is None

    commit = "a" * 40
    monkeypatch.setattr(command_version, "read_direct_url", lambda: {
        "url": "https://example.invalid/spec-kit",
        "vcs_info": {"vcs": "git", "commit_id": commit},
    })
    result = CliRunner().invoke(app, ["version", "--json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["source"] == f"git+https://example.invalid/spec-kit@{commit}"


def test_version_reports_invalid_recorded_state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(command_version, "read_direct_url", lambda: None)
    state = tmp_path / ".specify" / "core.json"
    state.parent.mkdir()
    state.write_text('{"source": null}', encoding="utf-8")

    result = CliRunner().invoke(app, ["version", "--json"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "valid source" in json.loads(result.stderr)["error"]


def test_version_refuses_core_state_outside_project(tmp_path, monkeypatch):
    import pytest

    project = tmp_path / "project"
    project.mkdir()
    external = tmp_path / "outside"
    external.mkdir()
    (external / "core.json").write_text("{}", encoding="utf-8")
    try:
        (project / ".specify").symlink_to(external, target_is_directory=True)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("Windows symlink creation requires privileges")
        raise
    monkeypatch.chdir(project)
    monkeypatch.setattr(command_version, "read_direct_url", lambda: None)

    result = CliRunner().invoke(app, ["version", "--json"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "symlink" in json.loads(result.stderr)["error"].lower()
