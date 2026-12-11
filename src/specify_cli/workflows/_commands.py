"""Shared infrastructure and registration for ``speckit workflow`` commands.

Decorated handlers live in command modules matching the CLI surface.
"""
from __future__ import annotations

import contextlib
import json
import math
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import typer
from rich.markup import escape as _escape_markup

from .._console import console, err_console
from .._project import _resolve_init_dir_override as _resolve_init_dir_override

if TYPE_CHECKING:
    from .engine import RunState

workflow_app = typer.Typer(
    name="workflow",
    help="Run, resume, and inspect local workflows",
    add_completion=False,
)


def _error_console(json_output: bool):
    """Console for error text: stderr under ``--json`` so the JSON stdout
    stream stays parseable, the normal console otherwise.
    """
    return err_console if json_output else console


def _fail_workflow_execution(
    exc: Exception, *, json_output: bool, state: Any, resume: bool = False,
):
    """Report execution failures with the actual, context-local run state."""
    if json_output:
        payload = _workflow_run_payload(state) if state is not None else {
            "run_id": None, "workflow_id": None,
            "current_step_id": None, "current_step_index": None,
        }
        payload.update(status="failed", error=str(exc))
        _emit_workflow_json(payload)
    else:
        label = "Resume failed" if resume else "Workflow failed"
        console.print(f"[red]{label}:[/red] {_escape_markup(str(exc))}")
    raise typer.Exit(1) from exc


def _fail_recorded_run(
    exc: Exception, *, json_output: bool, state: Any, resume: bool = False,
) -> None:
    """Report *exc* as the run's outcome when the engine recorded it as one.

    ``WorkflowEngine.execute``/``resume`` persist an exception raised while
    steps run (an expression error, say) as the run's ``failed`` status and
    error, and mark that exception on the in-memory state, before re-raising
    it. Errors raised before that point, such as input validation or a refused
    resume, are not marked even when a loaded failed run carries the same
    message, so this returns and the caller reports them as before.
    """
    if state is not None and getattr(state, "_recorded_exception", None) is exc:
        _fail_workflow_execution(
            exc, json_output=json_output, state=state, resume=resume
        )


def _parse_input_values(
    input_values: list[str] | None, *, json_output: bool = False
) -> dict[str, Any]:
    """Parse repeated ``key=value`` CLI inputs into a dict.

    Shared by ``workflow run`` and ``workflow resume``. Exits with an error
    on any entry missing ``=``.
    """
    inputs: dict[str, Any] = {}
    for kv in input_values or []:
        if "=" not in kv:
            _error_console(json_output).print(
                f"[red]Error:[/red] Invalid input format: {kv!r} (expected key=value)"
            )
            raise typer.Exit(1)
        key, _, value = kv.partition("=")
        inputs[key.strip()] = value.strip()
    return inputs


def _reject_unsafe_workflow_storage(project_root: Path) -> None:
    """Refuse symlinked workflow storage directories before workflow commands run."""
    from ._storage import WorkflowStorageError, validate_workflow_storage

    try:
        validate_workflow_storage(project_root)
    except (OSError, WorkflowStorageError) as exc:
        err_console.print(f"[red]Error:[/red] {_escape_markup(str(exc))}")
        raise typer.Exit(1) from exc


def _require_specify_project() -> Path:
    from .._project import ProjectResolutionError, render_project_error, resolve_specify_project_root

    try:
        project_root = resolve_specify_project_root()
    except ProjectResolutionError as exc:
        render_project_error(exc)
    _reject_unsafe_workflow_storage(project_root)
    return project_root


def _failed_step_error(state: Any) -> str | None:
    """Terminal error for a failed/aborted run, if any.

    Returns the run-level error persisted by the engine at the moment
    the run terminated. Returns ``None`` for non-terminal statuses so
    the caller can print unconditionally.
    """
    if getattr(state.status, "value", state.status) not in ("failed", "aborted"):
        return None
    return getattr(state, "error", None)


def _workflow_run_payload(state: Any) -> dict[str, Any]:
    """Machine-readable summary of a run/resume outcome."""
    payload = {
        "run_id": state.run_id,
        "workflow_id": state.workflow_id,
        "status": state.status.value,
        "current_step_id": state.current_step_id,
        "current_step_index": state.current_step_index,
    }
    gate = _gate_outcome(state)
    if gate is not None:
        payload["gate"] = gate
    from .handoff import pending_request

    request = pending_request(state)
    if request is not None:
        payload["request"] = request
    error = _failed_step_error(state)
    if error is not None:
        payload["error"] = error
    if getattr(state, "execution", None):
        from ._execution import scope_summaries

        scopes = scope_summaries(state.execution, state.status.value)
        if scopes:
            payload["workflow_scopes"] = scopes
    return payload


def _is_gate_step(step: dict[str, Any]) -> bool:
    """Whether a recorded step result is a gate.

    Prefers the persisted ``type`` field, but when it is absent — a run paused
    by an older version, whose step record predates ``type`` being stored —
    falls back to the gate's unique output signature: only ``GateStep`` writes
    an ``on_reject`` key. A record carrying a *different* known ``type`` is not
    a gate, so the fallback applies only when ``type`` is missing entirely.
    """
    step_type = step.get("type")
    if step_type == "gate":
        return True
    if step_type:
        return False
    output = step.get("output")
    return isinstance(output, dict) and "on_reject" in output


def _gate_outcome(state: Any) -> dict[str, Any] | None:
    """Gate detail for the structured outcome, when the run rests at a gate.

    A paused or gate-aborted run is otherwise indistinguishable from any
    other pause/abort in the machine-readable payload; surfacing the gate's
    prompt, options, and (after an interactive choice) the decision lets
    orchestrators drive review gates without parsing the human-facing stream.
    """
    # Two run states rest *on* a gate: `paused` (awaiting a decision) and
    # `aborted` (a gate rejected with `on_reject: abort` — the only path that
    # sets ABORTED, leaving current_step_id on that gate). Any other status —
    # notably `completed`/`failed` — must be suppressed: current_step_id is
    # not cleared when a run whose last executed step was a gate moves on, so
    # without this guard it would surface stale detail (run/resume/status).
    if getattr(state.status, "value", state.status) not in ("paused", "aborted"):
        return None
    step = (getattr(state, "step_results", None) or {}).get(state.current_step_id)
    step_id = state.current_step_id
    scope_path = None
    if getattr(state, "execution", None):
        from ._execution import active_step

        active = active_step(state.execution)
        if active is None:
            return None
        path, node, step_id = active
        scope_path = path[:-1]
        step = node.get("result")
    if not isinstance(step, dict) or not _is_gate_step(step):
        return None
    output = step.get("output") or {}
    # `message`, `options`, and `choice` may be non-string YAML literals in
    # legacy or synthetic records, so
    # normalise all three for a stable JSON schema: message → str, options →
    # list[str] | None, choice → str | None (None means no decision yet).
    message = output.get("message")
    choice = output.get("choice")
    detail = {
        "step_id": step_id,
        "message": None if message is None else str(message),
        "options": _normalize_gate_options(output.get("options")),
        "choice": None if choice is None else str(choice),
    }
    if scope_path:
        detail["scope_path"] = scope_path
    return detail


def _normalize_gate_options(options: Any) -> list[str] | None:
    """Normalise a gate's ``options`` to a stable ``list[str]`` (or ``None``).

    A valid gate stores a list, but an unvalidated workflow could leave a
    scalar or tuple. ``None`` stays ``None`` (no options); a list/tuple maps
    each element through ``str``; any other scalar becomes a single-element
    list — so the emitted JSON schema is always ``list[str] | None``. A bare
    string is treated as one option, never iterated character-by-character.
    """
    if options is None:
        return None
    if isinstance(options, (list, tuple)):
        return [str(o) for o in options]
    return [str(options)]


def _run_outcome_exit_code(status_value: str) -> int:
    """Exit code for a finished run/resume: non-zero on terminal failure.

    ``failed`` and ``aborted`` map to 1 so scripts and orchestrators can
    rely on the process exit code; ``completed`` and ``paused`` map to 0
    (paused is a legitimate waiting state, not a failure).
    """
    return 1 if status_value in ("failed", "aborted") else 0


# Real workflow definitions are tiny (largest shipped: ~67 nodes); this leaves
# >1000x headroom while capping the expansion of alias graphs. Callers that
# emit user-authored definitions pass it as ``max_nodes``.
_MAX_JSON_NODES = 100000

# Byte cap on each emitted definition. Nodes do not bound size: one alias can
# repeat a large scalar or deeply indented container many times, so the cap is
# enforced on the encoded output itself rather than estimated per value type.
_MAX_JSON_BYTES = 5 * 1024 * 1024

# Response-wide cap across all definitions of one response. Generous on
# purpose: many small bound workflow calls must pass, while a loop or fan-out
# repeating a near-limit definition must not multiply into gigabytes.
_MAX_RESPONSE_BYTES = 32 * 1024 * 1024

# Character cap on a non-string mapping key once stringified. Aliases rebuild
# every mapping, so an oversized key would otherwise be re-created per alias
# before the byte budget runs.
_MAX_JSON_KEY_CHARS = 256


class _ResponseBudget:
    """Bytes a whole response may use across several converted payloads."""

    def __init__(self, max_bytes: int | None = None) -> None:
        self.max_bytes = _MAX_RESPONSE_BYTES if max_bytes is None else max_bytes
        self.used = 0


def _check_json_byte_budget(
    plain: Any, response: _ResponseBudget | None = None
) -> None:
    """Raise ``ValueError`` once *plain* encodes to more than the byte cap.

    The encoding is streamed and discarded, so memory stays bounded even when
    aliases expand a small input into a huge document, and no value type can
    escape the budget. When *response* is given, the encoded size also counts
    against that shared response-wide budget.
    """
    total = 0
    for chunk in json.JSONEncoder(indent=2).iterencode(plain):
        total += len(chunk)
        if total > _MAX_JSON_BYTES:
            raise ValueError(
                "Workflow JSON output is too large to represent: it "
                f"exceeds {_MAX_JSON_BYTES} bytes"
            )
    if response is not None:
        response.used += total
        if response.used > response.max_bytes:
            raise ValueError(
                "Workflow JSON output is too large to represent: the "
                f"response exceeds {response.max_bytes} bytes"
            )


def _plain_workflow_json(
    payload: Any,
    *,
    max_nodes: int | None = None,
    response: _ResponseBudget | None = None,
) -> Any:
    """Convert *payload* to plain JSON-representable values.

    YAML-native scalars that JSON cannot represent (e.g. dates), mapping
    keys, and non-finite floats are stringified, so output is always plain
    JSON. Binary values are replaced by a ``<binary: N bytes>`` placeholder
    rather than emitted, and sets become lists sorted so that output does
    not depend on hash randomization.

    JSON has no way to share a reference, so a YAML alias graph must be
    duplicated into a tree; a non-recursive alias DAG can therefore expand
    exponentially even though it is linear on disk. Cycle detection alone
    lets that terminate, so a caller emitting user-authored definitions passes
    ``max_nodes`` to bound the expansion instead of rejecting every reused
    alias. The byte budget is measured by streaming the encoded output, so it
    covers every value type. Each call has its own node and byte budget, so
    independent definitions can be budgeted separately; an optional shared
    ``response`` budget additionally caps their combined encoded size. The budget is opt-in:
    payloads such as ``workflow status --json`` grow with the number of runs
    and must not be capped. Excessive nesting depth is always reported as
    ``ValueError``.
    """
    remaining_nodes = max_nodes
    # Set members are encoded once as sort keys; this total spans alias visits.
    set_key_bytes = 0

    def json_key(key: Any) -> str:
        """Canonicalize a mapping key to the property name json.dumps emits."""
        if isinstance(key, str):
            return key
        if isinstance(key, (bytes, bytearray)):
            return f"<binary: {len(key)} bytes>"
        if isinstance(key, (int, float, bool)) or key is None:
            text = json.dumps(key)
        else:
            text = str(key)
        if max_nodes is not None and len(text) > _MAX_JSON_KEY_CHARS:
            raise ValueError(
                "Workflow JSON output is too large to represent: a mapping "
                f"key exceeds {_MAX_JSON_KEY_CHARS} characters"
            )
        return text

    def plain_json(value: Any, active_containers: set[int]) -> Any:
        nonlocal remaining_nodes, set_key_bytes
        if remaining_nodes is not None:
            remaining_nodes -= 1
            if remaining_nodes < 0:
                raise ValueError(
                    "Workflow JSON output is too large to represent: it "
                    f"exceeds {max_nodes} nodes"
                )
        if isinstance(value, dict):
            container_id = id(value)
            if container_id in active_containers:
                raise ValueError(
                    "Workflow JSON output cannot represent recursive YAML aliases"
                )
            active_containers.add(container_id)
            try:
                result: dict[str, Any] = {}
                for key, item in value.items():
                    canonical = json_key(key)
                    if canonical in result:
                        raise ValueError(
                            "Workflow JSON output cannot represent duplicate "
                            f"mapping key {canonical!r}"
                        )
                    result[canonical] = plain_json(item, active_containers)
                return result
            finally:
                active_containers.remove(container_id)
        if isinstance(value, float) and not math.isfinite(value):
            return str(value)
        if isinstance(value, (list, tuple)):
            container_id = id(value)
            if container_id in active_containers:
                raise ValueError(
                    "Workflow JSON output cannot represent recursive YAML aliases"
                )
            active_containers.add(container_id)
            try:
                return [plain_json(item, active_containers) for item in value]
            finally:
                active_containers.remove(container_id)
        if isinstance(value, (bytes, bytearray)):
            return f"<binary: {len(value)} bytes>"
        if isinstance(value, (set, frozenset)):
            items = [plain_json(item, active_containers) for item in value]
            keyed = []
            for item in items:
                encoded = json.dumps(item)
                if max_nodes is not None:
                    set_key_bytes += len(encoded)
                    if set_key_bytes > _MAX_JSON_BYTES:
                        raise ValueError(
                            "Workflow JSON output is too large to represent: "
                            f"it exceeds {_MAX_JSON_BYTES} bytes"
                        )
                keyed.append((encoded, item))
            keyed.sort(key=lambda pair: pair[0])
            return [item for _, item in keyed]
        if isinstance(value, (str, int, float)) or value is None:
            return value
        return str(value)

    try:
        plain = plain_json(payload, set())
        if max_nodes is not None:
            _check_json_byte_budget(plain, response)
        return plain
    except RecursionError:
        raise ValueError(
            "Workflow JSON output is nested too deeply to represent"
        ) from None


def _emit_workflow_json(
    payload: dict[str, Any], *, max_nodes: int | None = None
) -> None:
    """Write a workflow payload as machine-readable JSON to stdout.

    Uses the builtin ``print`` rather than ``console.print`` so Rich
    markup interpretation, syntax highlighting, and line-wrapping can
    never alter the emitted JSON. See ``_plain_workflow_json`` for the
    value conversion and the opt-in ``max_nodes`` budget.
    """
    plain = _plain_workflow_json(payload, max_nodes=max_nodes)
    try:
        text = json.dumps(plain, indent=2)
    except RecursionError:
        raise ValueError(
            "Workflow JSON output is nested too deeply to represent"
        ) from None
    print(text)


def _load_run_state(run_id: str, project_root: Path) -> RunState:
    """Load a run's state; raise ValueError with a user-facing message on failure."""
    from .engine import RunState

    try:
        return RunState.load(run_id, project_root)
    except FileNotFoundError:
        raise ValueError(f"Run not found: {run_id}") from None
    except OSError as exc:
        raise ValueError(str(exc)) from exc
    except json.JSONDecodeError as exc:
        # Newer interpreters report pathological nesting as a decode error
        # rather than RecursionError.
        raise ValueError(f"Invalid run state for {run_id}: {exc}") from None
    except RecursionError:
        raise ValueError(
            f"Invalid run state for {run_id}: nested too deeply"
        ) from None


@contextlib.contextmanager
def _stdout_to_stderr_when(active: bool):
    """Redirect everything written to stdout onto stderr while *active*.

    Suppressing the banner and the step-start callback is not enough to
    keep a ``--json`` stream clean: individual steps may still write to
    stdout while the engine runs — the gate step prints its prompt,
    and the prompt step runs a subprocess that inherits the process's
    stdout file descriptor. Either would corrupt the single JSON object.

    Redirecting at the file-descriptor level (``dup2``) captures both
    Python-level writes and inherited-fd subprocess output, so step
    progress lands on stderr (still visible to a human) while stdout
    carries only the emitted JSON. A no-op when *active* is false.
    """
    if not active:
        yield
        return
    sys.stdout.flush()
    saved_stdout_fd = os.dup(1)
    try:
        os.dup2(2, 1)  # fd 1 (stdout) now points at fd 2 (stderr)
        with contextlib.redirect_stdout(sys.stderr):
            yield
    finally:
        sys.stdout.flush()
        os.dup2(saved_stdout_fd, 1)  # restore the real stdout
        os.close(saved_stdout_fd)


def register(app: typer.Typer) -> None:
    """Attach the workflow command group to the root Typer app."""
    from . import (  # noqa: F401 -- register handlers
        command_complete,
        command_definition,
        command_info,
        command_list,
        command_next,
        command_resume,
        command_run,
        command_status,
    )

    app.add_typer(workflow_app, name="workflow")
