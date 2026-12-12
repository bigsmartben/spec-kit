"""Harness execution protocol: step requests and recorded outcomes.

A ``command`` or ``prompt`` step pauses the run with a request that a Harness executes with
its own capabilities, then reports back through ``workflow complete``. The
request is stored in the paused step's result (``output.request``), so the
run's checkpoint is the only source of truth for what is pending.
"""

from __future__ import annotations

import uuid
from io import StringIO
from pathlib import Path
from typing import Any

from ..file_helper import FileHelper, FileHelperError
from .base import StepContext, StepResult, StepStatus

#: Private config key the executor uses to hand a step its handoff state.
HANDOFF_KEY = "__handoff__"

#: Step types that hand work to the Harness.
HANDOFF_STEP_TYPES = frozenset({"command", "prompt"})

REMOVED_DEFAULTS = frozenset({"integration", "model", "options", "reasoning_effort", "context_size"})
REMOVED_STEP_FIELDS = REMOVED_DEFAULTS | {
    "integration_args", "integration_options", "capture", "capture_max_bytes", "timeout",
}

OUTCOME_STATUSES = ("completed", "failed")

#: Upper bound for an ``--output-file`` recorded into run state.
MAX_OUTPUT_BYTES = 1024 * 1024


class HandoffError(ValueError):
    """A step outcome that cannot be applied to the run."""


def unsupported_step_fields(config: dict[str, Any]) -> list[str]:
    return [
        f"'{field}' is not supported; command and prompt execution belongs to the Harness"
        for field in sorted(REMOVED_STEP_FIELDS.intersection(config))
    ]


def skill_name(command: str) -> str:
    """Harness-neutral Skill name for a Spec Kit command (``speckit.tasks``)."""
    return command.replace(".", "-")


def handoff_step(
    config: dict[str, Any],
    context: StepContext,
    *,
    kind: str,
    base_output: dict[str, Any],
    operation: str | None = None,
    args: str | None = None,
    prompt: str | None = None,
) -> StepResult:
    """Issue, reissue, or settle this step's request.

    The executor passes the step's previous request, its status, and any
    matching outcome under :data:`HANDOFF_KEY`. Without an outcome the step
    pauses with a request; a pending request is reissued unchanged so the
    Harness can keep its id across ``resume``. After a failed attempt a new
    request is issued with the next attempt number.
    """
    step_id = str(config.get("id", "?"))
    if context.inside_fan_out:
        return StepResult(
            status=StepStatus.FAILED,
            output={**base_output, "dispatched": False},
            error=(
                f"Step {step_id!r} cannot hand off to the Harness inside a fan-out template."
            ),
        )

    state = config.get(HANDOFF_KEY)
    state = state if isinstance(state, dict) else {}
    previous = state.get("request")
    previous = previous if isinstance(previous, dict) else None
    outcome = state.get("outcome")
    output = {**base_output, "dispatched": False, "handoff": True}

    if previous is not None and isinstance(outcome, dict):
        completed = outcome["status"] == "completed"
        error = outcome.get("error")
        if not completed and not error:
            error = f"Step {step_id!r} failed in the Harness."
        output.update(
            request=previous,
            status=outcome["status"],
            output=outcome.get("output"),
            evidence=list(outcome.get("evidence") or []),
            error=error,
            exit_code=0 if completed else 1,
        )
        return StepResult(
            status=StepStatus.COMPLETED if completed else StepStatus.FAILED,
            output=output,
            error=None if completed else error,
        )

    request = {
        "run_id": context.run_id,
        "step_id": str(state.get("step_id") or step_id),
        "kind": kind,
    }
    if kind == "prompt":
        request["prompt"] = prompt or ""
    else:
        request.update(operation=operation, skill=skill_name(operation or ""))
        request["args"] = args or ""

    if previous is not None and state.get("previous_status") == "paused":
        attempt = previous.get("attempt", 1)
        if _same_work(previous, request):
            output["request"] = previous
            return StepResult(status=StepStatus.PAUSED, output=output)
    elif previous is not None:
        attempt = previous.get("attempt", 0) + 1
    else:
        attempt = 1
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 1:
        attempt = 1
    output["request"] = {
        "request_id": str(uuid.uuid4()),
        **request,
        "attempt": attempt,
    }
    return StepResult(status=StepStatus.PAUSED, output=output)


def _same_work(previous: dict[str, Any], request: dict[str, Any]) -> bool:
    return all(previous.get(key) == value for key, value in request.items())


def handoff_state(
    node: dict[str, Any], step_id: str, outcome: dict[str, Any] | None
) -> tuple[dict[str, Any], bool]:
    """Build the handoff state for a step about to execute.

    Returns the state and whether *outcome* was consumed by this step.
    """
    result = node.get("result")
    result = result if isinstance(result, dict) else {}
    output = result.get("output")
    previous = output.get("request") if isinstance(output, dict) else None
    previous = previous if isinstance(previous, dict) else None
    state: dict[str, Any] = {
        "step_id": step_id,
        "request": previous,
        "previous_status": result.get("status"),
    }
    consumed = (
        outcome is not None
        and previous is not None
        and result.get("status") == "paused"
        and previous.get("request_id") == outcome.get("request_id")
    )
    if consumed:
        state["outcome"] = outcome
    return state, consumed


def pending_request(state: Any) -> dict[str, Any] | None:
    """The run's single pending step request, if it is paused on one."""
    if getattr(state.status, "value", state.status) != "paused":
        return None
    execution = getattr(state, "execution", None)
    if not execution:
        return None
    from ._execution import active_step

    active = active_step(execution)
    if active is None:
        return None
    _, node, _ = active
    result = node.get("result")
    if not isinstance(result, dict) or result.get("status") != "paused":
        return None
    output = result.get("output")
    request = output.get("request") if isinstance(output, dict) else None
    if isinstance(request, dict) and isinstance(request.get("request_id"), str):
        return request
    return None


def build_outcome(
    request_id: str,
    status: str,
    *,
    output: str | None = None,
    evidence: list[str] | tuple[str, ...] = (),
    error: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize a Harness outcome."""
    if not isinstance(request_id, str) or not request_id.strip():
        raise HandoffError("A request id is required.")
    if status not in OUTCOME_STATUSES:
        raise HandoffError(
            f"Invalid status {status!r}: expected one of {', '.join(OUTCOME_STATUSES)}."
        )
    paths: list[str] = []
    for item in evidence:
        if not isinstance(item, str) or not item.strip():
            raise HandoffError("Evidence paths must be non-empty strings.")
        paths.append(item)
    if output is not None and not isinstance(output, str):
        raise HandoffError("Output must be text.")
    if error is not None and not isinstance(error, str):
        raise HandoffError("Error must be text.")
    return {
        "request_id": request_id,
        "status": status,
        "output": output,
        "evidence": paths,
        "error": error or None,
    }


def read_output_file(path: Path) -> str:
    """Read a Harness output file as UTF-8 text within the size limit."""
    try:
        with FileHelper(path.parent) as files, files.open_read(path.name) as stream:
            payload = stream.read(MAX_OUTPUT_BYTES + 1)
        if len(payload) > MAX_OUTPUT_BYTES:
            raise HandoffError(
                f"Output file {path} exceeds the limit of {MAX_OUTPUT_BYTES} bytes."
            )
        return StringIO(payload.decode("utf-8"), newline=None).read()
    except FileNotFoundError as exc:
        raise HandoffError(f"Output file not found: {path}") from exc
    except UnicodeDecodeError as exc:
        raise HandoffError(f"Output file {path} is not UTF-8 text.") from exc
    except (OSError, FileHelperError) as exc:
        raise HandoffError(f"Cannot read output file {path}: {exc}") from exc


def check_outcome(state: Any, outcome: dict[str, Any]) -> dict[str, Any]:
    """Return the pending request *outcome* settles, or raise ``HandoffError``."""
    status = getattr(state.status, "value", state.status)
    if status != "paused":
        raise HandoffError(
            f"Run {state.run_id!r} is {status}; it has no pending step request."
        )
    request = pending_request(state)
    if request is None:
        raise HandoffError(f"Run {state.run_id!r} has no pending step request.")
    if request["request_id"] != outcome["request_id"]:
        raise HandoffError(
            f"Request {outcome['request_id']!r} is not the pending request of run "
            f"{state.run_id!r}; the pending request is {request['request_id']!r}."
        )
    return request
