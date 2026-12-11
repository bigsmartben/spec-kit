"""Inspect local workflow definitions and their steps."""

import pytest
from typer.testing import CliRunner

from specify_cli import app


def test_info_renders_definition_and_step_graph(project_dir, monkeypatch):
    monkeypatch.chdir(project_dir)
    directory = project_dir / ".specify" / "workflows" / "review"
    directory.mkdir()
    (directory / "workflow.yml").write_text(
        "workflow:\n  id: review\n  name: 'My [workflow]'\n  version: 1.0.0\n"
        "  author: 'Jane [Doe]'\n  description: 'Review [specification]'\n"
        "inputs: {spec: {type: string, required: true}}\n"
        "steps: [{id: gate, type: gate, message: Review}]\n",
        encoding="utf-8",
    )

    result = CliRunner().invoke(app, ["workflow", "info", "review"])

    assert result.exit_code == 0, result.output
    for text in ("My [workflow]", "Jane [Doe]", "Review [specification]", "spec (string)", "gate [gate]"):
        assert text in result.stdout


@pytest.mark.parametrize(
    ("workflow_id", "message"),
    [("ghost", "not found"), ("ghost [wf]", "Invalid workflow ID"), ("../escape", "Invalid workflow ID")],
)
def test_info_refuses_missing_or_invalid_id(project_dir, monkeypatch, workflow_id, message):
    monkeypatch.chdir(project_dir)

    result = CliRunner().invoke(app, ["workflow", "info", workflow_id])

    assert result.exit_code == 1
    assert workflow_id in result.stderr
    assert message in result.stderr
