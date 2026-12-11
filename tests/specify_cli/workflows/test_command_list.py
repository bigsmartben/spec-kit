"""Discovery reads only local workflow definitions."""

import pytest
from typer.testing import CliRunner

from specify_cli import app


def test_list_reads_local_definitions_and_ignores_legacy_registry(project_dir, monkeypatch):
    monkeypatch.chdir(project_dir)
    root = project_dir / ".specify" / "workflows"
    (root / ".registry").write_text("not JSON", encoding="utf-8")
    for directory in ("demo", "bad", "orphan", "runs"):
        (root / directory).mkdir()
    (root / "demo" / "workflow.yml").write_text(
        "workflow: {id: demo, name: 'Demo [workflow]', version: 1.0.0}\n"
        "steps: [{id: go, command: speckit.tasks}]\n",
        encoding="utf-8",
    )
    (root / "bad" / "workflow.yml").write_text("invalid: [", encoding="utf-8")

    result = CliRunner().invoke(app, ["workflow", "list"])

    assert result.exit_code == 0, result.output
    assert "Demo [workflow] (demo) v1.0.0" in result.stdout
    assert "Skipping workflow 'bad'" in result.stderr
    assert "orphan" not in result.output
    assert (root / ".registry").read_text(encoding="utf-8") == "not JSON"


def test_list_missing_workflow_storage_is_read_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    marker = tmp_path / ".specify"
    marker.mkdir()

    result = CliRunner().invoke(app, ["workflow", "list"])

    assert result.exit_code == 0, result.output
    assert "No local workflows" in result.stdout
    assert list(marker.iterdir()) == []


def test_list_refuses_symlinked_workflow_storage(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    marker = tmp_path / ".specify"
    marker.mkdir()
    try:
        (marker / "workflows").symlink_to(tmp_path, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlinks unavailable: {exc}")

    result = CliRunner().invoke(app, ["workflow", "list"])

    assert result.exit_code == 1
    assert "symlinked .specify/workflows" in result.stderr
