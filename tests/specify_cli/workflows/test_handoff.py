"""Tests for the Harness execution protocol (``workflows.handoff``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from specify_cli.workflows.base import StepContext, StepStatus
from specify_cli.workflows.engine import RunState, WorkflowEngine
from specify_cli.workflows.handoff import (
    HANDOFF_KEY,
    HandoffError,
    build_outcome,
    check_outcome,
    handoff_step,
    pending_request,
    read_output_file,
)

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"

TWO_STEP = """
schema_version: "1.0"
workflow:
  id: "two"
  name: "Two"
  version: "1.0.0"
inputs:
  spec:
    type: string
    default: "build it"
steps:
  - id: draft
    command: speckit.specify
    input:
      args: "{{ inputs.spec }}"
  - id: echo
    type: prompt
    prompt: "Saw: {{ steps.draft.output.output }}"
"""


def _engine(project_dir: Path) -> WorkflowEngine:
    return WorkflowEngine(project_dir)


def _start(project_dir: Path, text: str = TWO_STEP) -> RunState:
    path = project_dir / "wf.yml"
    path.write_text(text, encoding="utf-8")
    engine = _engine(project_dir)
    return engine.execute(engine.load_workflow(str(path)), {})


def _state_file(project_dir: Path, run_id: str) -> Path:
    return project_dir / ".specify" / "workflows" / "runs" / run_id / "state.json"


class TestHandoffStep:
    def test_fan_out_cannot_hand_off(self):
        result = handoff_step(
            {"id": "x"},
            StepContext(inside_fan_out=True),
            kind="command",
            base_output={},
            operation="speckit.tasks",
        )
        assert result.status == StepStatus.FAILED
        assert "fan-out" in result.error

    def test_pending_request_reissued_unchanged(self):
        context = StepContext(run_id="r1")
        first = handoff_step(
            {"id": "t"}, context, kind="command", base_output={},
            operation="speckit.tasks", args="a",
        )
        request = first.output["request"]
        again = handoff_step(
            {"id": "t", HANDOFF_KEY: {"request": request, "previous_status": "paused"}},
            context, kind="command", base_output={},
            operation="speckit.tasks", args="a",
        )
        assert again.status == StepStatus.PAUSED
        assert again.output["request"] == request

    def test_changed_work_gets_new_request(self):
        context = StepContext(run_id="r1")
        first = handoff_step(
            {"id": "t"}, context, kind="command", base_output={},
            operation="speckit.tasks", args="a",
        )
        request = first.output["request"]
        again = handoff_step(
            {"id": "t", HANDOFF_KEY: {"request": request, "previous_status": "paused"}},
            context, kind="command", base_output={},
            operation="speckit.tasks", args="b",
        )
        assert again.output["request"]["request_id"] != request["request_id"]
        assert again.output["request"]["args"] == "b"


class TestBuildOutcome:
    def test_rejects_unknown_status(self):
        with pytest.raises(HandoffError, match="Invalid status"):
            build_outcome("id", "done")

    def test_rejects_empty_request_id(self):
        with pytest.raises(HandoffError, match="request id"):
            build_outcome(" ", "completed")

    def test_rejects_blank_evidence(self):
        with pytest.raises(HandoffError, match="Evidence"):
            build_outcome("id", "completed", evidence=[""])

    def test_normalizes_fields(self):
        assert build_outcome("id", "failed", evidence=["a.md"], error="") == {
            "request_id": "id",
            "status": "failed",
            "output": None,
            "evidence": ["a.md"],
            "error": None,
        }


class TestReadOutputFile:
    def test_reads_utf8(self, tmp_path):
        path = tmp_path / "out.txt"
        path.write_bytes("résumé\r\nok".encode("utf-8"))
        assert read_output_file(path) == "résumé\nok"

    def test_missing_file(self, tmp_path):
        with pytest.raises(HandoffError, match="not found"):
            read_output_file(tmp_path / "nope.txt")

    def test_enforces_byte_limit(self, tmp_path, monkeypatch):
        from specify_cli.workflows import handoff

        monkeypatch.setattr(handoff, "MAX_OUTPUT_BYTES", 3)
        path = tmp_path / "out.txt"
        path.write_bytes(b"abc")
        assert read_output_file(path) == "abc"
        path.write_text("éé", encoding="utf-8")
        with pytest.raises(HandoffError, match="limit"):
            read_output_file(path)

    def test_does_not_follow_output_symlink(self, tmp_path):
        target = tmp_path / "target.txt"
        target.write_text("target", encoding="utf-8")
        link = tmp_path / "link.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            pytest.skip("symlinks unavailable")
        with pytest.raises(HandoffError, match="symlink"):
            read_output_file(link)

    def test_non_utf8(self, tmp_path):
        path = tmp_path / "out.txt"
        path.write_bytes(b"\xff\xfe\x00")
        with pytest.raises(HandoffError, match="UTF-8"):
            read_output_file(path)


class TestEngineHandoff:
    def test_command_step_pauses_with_request(self, project_dir):
        state = _start(project_dir)
        assert state.status.value == "paused"
        request = pending_request(state)
        assert request["kind"] == "command"
        assert request["operation"] == "speckit.specify"
        assert request["skill"] == "speckit-specify"
        assert request["args"] == "build it"
        assert request["attempt"] == 1
        assert request["run_id"] == state.run_id
        assert request["step_id"] == "draft"

    def test_resume_without_outcome_keeps_request(self, project_dir):
        state = _start(project_dir)
        request = pending_request(state)
        resumed = _engine(project_dir).resume(state.run_id)
        assert pending_request(resumed) == request

    def test_outcome_output_visible_to_expressions(self, project_dir):
        state = _start(project_dir)
        request = pending_request(state)
        outcome = build_outcome(
            request["request_id"], "completed", output="spec.md", evidence=["spec.md"]
        )
        resumed = _engine(project_dir).resume(state.run_id, outcome=outcome)
        follow = pending_request(resumed)
        assert follow["kind"] == "prompt"
        assert follow["prompt"] == "Saw: spec.md"
        draft = resumed.step_results["draft"]
        assert draft["status"] == "completed"
        assert draft["output"]["status"] == "completed"
        assert draft["output"]["evidence"] == ["spec.md"]
        assert draft["output"]["exit_code"] == 0

    def test_failed_outcome_fails_run_and_retry_increments_attempt(self, project_dir):
        state = _start(project_dir)
        request = pending_request(state)
        outcome = build_outcome(request["request_id"], "failed", error="boom")
        failed = _engine(project_dir).resume(state.run_id, outcome=outcome)
        assert failed.status.value == "failed"
        assert "boom" in (failed.error or "")
        retried = _engine(project_dir).resume(state.run_id)
        retry = pending_request(retried)
        assert retry["attempt"] == 2
        assert retry["request_id"] != request["request_id"]

    @pytest.mark.parametrize("case", ["mismatched", "duplicate", "stale"])
    def test_invalid_outcomes_leave_state_unchanged(self, project_dir, case):
        state = _start(project_dir)
        request = pending_request(state)
        engine = _engine(project_dir)
        if case == "mismatched":
            request_id = "not-the-request"
        elif case == "duplicate":
            outcome = build_outcome(request["request_id"], "completed", output="x")
            engine.resume(state.run_id, outcome=outcome)
            request_id = request["request_id"]
        else:
            failed = build_outcome(request["request_id"], "failed")
            engine.resume(state.run_id, outcome=failed)
            engine.resume(state.run_id)
            request_id = request["request_id"]
        before = _state_file(project_dir, state.run_id).read_bytes()
        with pytest.raises(HandoffError):
            _engine(project_dir).resume(
                state.run_id, outcome=build_outcome(request_id, "completed")
            )
        assert _state_file(project_dir, state.run_id).read_bytes() == before

    def test_outcome_for_unpaused_run_rejected(self, project_dir):
        state = _start(project_dir)
        state = RunState.load(state.run_id, project_dir)
        with pytest.raises(HandoffError):
            check_outcome(
                type("S", (), {"status": "completed", "run_id": state.run_id})(),
                build_outcome("x", "completed"),
            )


class TestContracts:
    def test_request_and_outcome_match_schemas(self, project_dir):
        jsonschema = pytest.importorskip("jsonschema")
        request_schema = json.loads(
            (CONTRACTS / "step-request.schema.json").read_text(encoding="utf-8")
        )
        outcome_schema = json.loads(
            (CONTRACTS / "step-outcome.schema.json").read_text(encoding="utf-8")
        )
        state = _start(project_dir)
        request = pending_request(state)
        jsonschema.validate(request, request_schema)
        outcome = build_outcome(request["request_id"], "completed", output="ok")
        jsonschema.validate(outcome, outcome_schema)
        resumed = _engine(project_dir).resume(state.run_id, outcome=outcome)
        jsonschema.validate(pending_request(resumed), request_schema)
