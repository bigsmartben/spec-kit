"""Build and exercise the public Core distribution in separate processes."""

import configparser
import json
import os
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest

REPO = Path(__file__).resolve().parents[2]
PREFIX = "specify_cli/"
PIN = "git+https://github.com/bigsmartben/spec-kit@0123456789012345678901234567890123456789"
SKILLS = {
    f"speckit-{name}" for name in (
        "analyze", "checklist", "clarify", "constitution", "converge",
        "implement", "specify", "tasks",
    )
}

pytestmark = pytest.mark.skipif(
    os.environ.get("SPECKIT_TEST_WHEEL") != "1",
    reason="Set SPECKIT_TEST_WHEEL=1 to build and run the wheel through uvx",
)


def run(*args, cwd, env=None, expected=0):
    result = subprocess.run(
        args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
        encoding="utf-8", timeout=180, check=False,
    )
    assert result.returncode == expected, (args, result.stdout, result.stderr)
    return result.stdout


@pytest.fixture(scope="module")
def wheel(tmp_path_factory):
    built = os.environ.get("SPECKIT_TEST_WHEEL_PATH")
    if built:
        path = Path(built).resolve(strict=True)
        assert path.is_file() and path.suffix == ".whl"
        return path
    output = tmp_path_factory.mktemp("wheel")
    run("uv", "build", "--wheel", "--out-dir", str(output), cwd=REPO)
    (wheel_path,) = output.glob("*.whl")
    return wheel_path


def test_wheel_contains_only_core(wheel):
    with ZipFile(wheel) as archive:
        paths = archive.namelist()
        (metadata,) = [p for p in paths if p.endswith(".dist-info/entry_points.txt")]
        config = configparser.ConfigParser()
        config.read_string(archive.read(metadata).decode("utf-8"))
    assert dict(config["console_scripts"]) == {
        "speckit": "specify_cli:main",
        "speckit-install": "specify_cli.core.installer_cli:main",
    }
    modules = {p.removeprefix(PREFIX).split("/", 1)[0] for p in paths if p.startswith(PREFIX)}
    assert modules == {
        "__init__.py", "_assets.py", "_console.py", "_file_handles.py", "_file_policy.py",
        "_json_cli.py", "_project.py", "_windows_abi.py", "command_check.py",
        "command_version.py", "core", "core_pack", "file_helper.py", "workflows",
    }
    assets = {p.removeprefix(PREFIX + "core_pack/") for p in paths if p.startswith(PREFIX + "core_pack/")}
    assert {p.split("/", 1)[0] for p in assets} == {
        "commands", "contracts", "scripts", "skills", "templates", "workflows",
    }
    assert {p for p in assets if p.startswith("contracts/")} == {
        "contracts/step-outcome.schema.json", "contracts/step-request.schema.json",
    }
    assert {p for p in assets if p.startswith("workflows/")} == {"workflows/speckit/workflow.yml"}
    assert {p for p in assets if p.startswith("commands/")} == {
        f"commands/{name.removeprefix('speckit-')}.md" for name in SKILLS
    }
    assert "skills/speckit-init/SKILL.md" in assets
    for package in ("catalog", "function", "overlay", "step/catalog", "step/github", "step/init", "step/slot"):
        assert not any(p.startswith(f"{PREFIX}workflows/{package}/") for p in paths)


def test_global_bootstrap_and_resumable_run_from_wheel(wheel, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    global_skills = tmp_path / "global-skills"
    env = os.environ.copy()
    for name in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT"):
        env.pop(name, None)
    bin_dir = tmp_path / "tool-bin"
    env.update(
        UV_TOOL_DIR=str(tmp_path / "tools"),
        UV_TOOL_BIN_DIR=str(bin_dir),
        PYTHONUTF8="1",
        PATH=str(bin_dir) + os.pathsep + env["PATH"],
    )
    executables = ("specify", "speckit", "speckit-install")
    before = {name: shutil.which(name, path=env["PATH"]) for name in executables}
    run("uvx", "--from", str(wheel), "speckit-install", "--dest", str(global_skills),
        "--source", PIN, cwd=project, env=env)
    assert f"uvx --from {PIN} speckit" in (
        global_skills / "speckit-init" / "SKILL.md"
    ).read_text(encoding="utf-8")

    def engine(*args, expected=0):
        return json.loads(run("uvx", "--from", str(wheel), "speckit", *args, "--json",
                              cwd=project, env=env, expected=expected))

    assert engine("core", "install", "--source", PIN, "--script", "py")["ok"]
    assert {p.parent.name for p in (project / ".specify" / "skills").glob("*/SKILL.md")} == SKILLS
    assert engine("core", "status")["missing"] == []
    assert engine("version")["source"] == PIN
    start = engine("workflow", "run", "speckit", "--input", "spec=Verify a local delivery")
    run_id = start["run_id"]

    def next_action():
        return engine("workflow", "next", run_id)

    def complete(skill, *args, status="completed", expected=0):
        action = next_action()
        assert action["type"] == "request"
        request = action["request"]
        assert request["skill"] == skill
        return engine("workflow", "complete", run_id, "--request", request["request_id"],
                      "--status", status, *args, expected=expected)

    assert next_action()["request"] == start["request"]
    first_gate = complete("speckit-specify")
    assert first_gate["gate"]["step_id"] == "review-spec"
    assert next_action()["type"] == "gate"
    engine("workflow", "resume", run_id, "--input", "speckit_review_spec_verdict=approve")
    assert next_action()["request"]["skill"] == "speckit-tasks"
    state = project / ".specify" / "workflows" / "runs" / run_id / "state.json"
    checkpoint = state.read_bytes()
    run("uvx", "--from", str(wheel), "speckit", "workflow", "complete", run_id,
        "--request", start["request"]["request_id"], "--status", "completed", "--json",
        cwd=project, env=env, expected=1)
    assert state.read_bytes() == checkpoint
    task_request = next_action()["request"]
    failure = complete("speckit-tasks", "--error", "Harness interrupted",
                       status="failed", expected=1)
    assert failure["status"] == "failed"
    assert next_action()["type"] == "resume"
    resumed = engine("workflow", "resume", run_id)["request"]
    assert resumed["request_id"] != task_request["request_id"]
    assert resumed["attempt"] == task_request["attempt"] + 1
    evidence = project / "task-evidence.txt"
    evidence.write_text("Work packages verified.", encoding="utf-8")
    complete("speckit-tasks", "--output-file", str(evidence), "--evidence", evidence.name)
    tasks = json.loads(state.read_text(encoding="utf-8"))["step_results"]["tasks"]["output"]
    assert tasks["output"] == "Work packages verified."
    assert tasks["evidence"] == [evidence.name]
    assert complete("speckit-implement")["status"] == "completed"
    assert next_action()["type"] == "done"
    assert engine("workflow", "definition", run_id)["definition"]["workflow"]["id"] == "speckit"

    declined = engine("workflow", "run", "speckit", "--input", "spec=Decline this feature")
    run_id = declined["run_id"]
    complete("speckit-specify")
    rejected = engine("workflow", "resume", run_id, "--input",
                      "speckit_review_spec_verdict=reject", expected=1)
    assert rejected["status"] == "aborted"
    assert next_action()["type"] == "none"
    assert {name: shutil.which(name, path=env["PATH"]) for name in executables} == before
    assert not bin_dir.exists() or not list(bin_dir.iterdir())
