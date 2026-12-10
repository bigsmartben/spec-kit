"""Tests for ``specify workflow complete``, driven by a fake Harness."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

REPO = Path(__file__).resolve().parents[3]
SPECKIT = REPO / "workflows" / "speckit" / "workflow.yml"


def _invoke(project_dir: Path, args: list[str]):
    from specify_cli import app

    with patch.object(Path, "cwd", return_value=project_dir):
        return CliRunner().invoke(app, args, catch_exceptions=False)


def _json(result) -> dict:
    return json.loads(result.stdout)


def _state_file(project_dir: Path, run_id: str) -> Path:
    return project_dir / ".specify" / "workflows" / "runs" / run_id / "state.json"


class FakeHarness:
    """Executes step requests and gate decisions through the public CLI."""

    def __init__(self, project_dir: Path, verdict: str = "approve"):
        self.project_dir = project_dir
        self.verdict = verdict
        self.executed: list[str] = []

    def complete(self, payload: dict, status: str = "completed") -> dict:
        request = payload["request"]
        self.executed.append(request["skill"])
        out = self.project_dir / f"{request['step_id']}.out"
        out.write_text(f"{request['skill']} done", encoding="utf-8")
        result = _invoke(
            self.project_dir,
            [
                "workflow", "complete", payload["run_id"],
                "--request", request["request_id"],
                "--status", status,
                "--output-file", str(out),
                "--evidence", f"specs/{request['step_id']}.md",
                "--json",
            ],
        )
        return _json(result)

    def drive(self, payload: dict) -> dict:
        while payload["status"] == "paused":
            if "request" in payload:
                payload = self.complete(payload)
            else:
                gate = payload["gate"]
                assert gate["step_id"] == "review-spec"
                result = _invoke(
                    self.project_dir,
                    [
                        "workflow", "resume", payload["run_id"],
                        "--input", f"speckit_review_spec_verdict={self.verdict}",
                        "--json",
                    ],
                )
                payload = _json(result)
        return payload


def _start(project_dir: Path) -> dict:
    return _json(
        _invoke(
            project_dir,
            ["workflow", "run", str(SPECKIT), "--input", "spec=Build a todo app", "--json"],
        )
    )


def test_speckit_workflow_completes_without_integration(project_dir):
    first = _start(project_dir)
    assert first["status"] == "paused"
    assert first["request"]["skill"] == "speckit-specify"
    harness = FakeHarness(project_dir)
    final = harness.drive(first)
    assert final["status"] == "completed"
    assert harness.executed == ["speckit-specify", "speckit-tasks", "speckit-implement"]
    state = json.loads(_state_file(project_dir, first["run_id"]).read_text("utf-8"))
    tasks = state["step_results"]["tasks"]["output"]
    assert tasks["output"] == "speckit-tasks done"
    assert tasks["evidence"] == ["specs/tasks.md"]


def test_gate_reject_aborts(project_dir):
    final = FakeHarness(project_dir, verdict="reject").drive(_start(project_dir))
    assert final["status"] == "aborted"
    assert final["gate"]["choice"] == "reject"


def test_failed_outcome_fails_run(project_dir):
    first = _start(project_dir)
    payload = FakeHarness(project_dir).complete(first, status="failed")
    assert payload["status"] == "failed"
    assert "speckit-specify" not in json.dumps(payload.get("request", {}))
    retry = _json(_invoke(project_dir, ["workflow", "resume", first["run_id"], "--json"]))
    assert retry["request"]["attempt"] == 2


def test_mismatched_request_rejected_without_state_change(project_dir):
    first = _start(project_dir)
    before = _state_file(project_dir, first["run_id"]).read_bytes()
    result = _invoke(
        project_dir,
        ["workflow", "complete", first["run_id"], "--request", "other", "--status", "completed"],
    )
    assert result.exit_code == 1
    assert "not the pending request" in result.output
    assert _state_file(project_dir, first["run_id"]).read_bytes() == before


def test_duplicate_complete_rejected_without_state_change(project_dir):
    first = _start(project_dir)
    harness = FakeHarness(project_dir)
    harness.complete(first)
    before = _state_file(project_dir, first["run_id"]).read_bytes()
    result = _invoke(
        project_dir,
        [
            "workflow", "complete", first["run_id"],
            "--request", first["request"]["request_id"], "--status", "completed",
        ],
    )
    assert result.exit_code == 1
    assert _state_file(project_dir, first["run_id"]).read_bytes() == before


def test_invalid_status_rejected(project_dir):
    first = _start(project_dir)
    before = _state_file(project_dir, first["run_id"]).read_bytes()
    result = _invoke(
        project_dir,
        [
            "workflow", "complete", first["run_id"],
            "--request", first["request"]["request_id"], "--status", "done",
        ],
    )
    assert result.exit_code == 1
    assert "Invalid status" in result.output
    assert _state_file(project_dir, first["run_id"]).read_bytes() == before


def test_missing_output_file_rejected(project_dir):
    first = _start(project_dir)
    result = _invoke(
        project_dir,
        [
            "workflow", "complete", first["run_id"],
            "--request", first["request"]["request_id"], "--status", "completed",
            "--output-file", str(project_dir / "missing.txt"),
        ],
    )
    assert result.exit_code == 1
    assert "not found" in result.output


def test_human_output_explains_how_to_complete(project_dir):
    result = _invoke(
        project_dir, ["workflow", "run", str(SPECKIT), "--input", "spec=x"]
    )
    assert result.exit_code == 0
    assert "workflow complete" in result.output
    assert "--request" in result.output
