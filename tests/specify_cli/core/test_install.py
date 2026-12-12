"""Tests for Core install, status, and uninstall operations."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from specify_cli.core.install import (
    CORE_STATE_FILE,
    LOCK_FILE,
    CoreInstallError,
    core_install,
    core_status,
    core_uninstall,
    plan_core_files,
)

SOURCE = "git+https://github.com/bigsmartben/spec-kit@0123456789abcdef"
TASKS_SKILL = ".specify/skills/speckit-tasks/SKILL.md"


def _install(root: Path, script_type: str = "sh", **kwargs) -> object:
    return core_install(root, source=SOURCE, script_type=script_type, **kwargs)


def _can_symlink(tmp_path: Path) -> bool:
    try:
        (tmp_path / "probe-link").symlink_to(tmp_path)
    except (OSError, NotImplementedError):
        return False
    (tmp_path / "probe-link").unlink()
    return True


def test_install_materializes_core(tmp_path: Path) -> None:
    result = _install(tmp_path)

    specify = tmp_path / ".specify"
    assert sorted(p.name for p in (specify / "skills").iterdir()) == [
        "speckit-analyze",
        "speckit-checklist",
        "speckit-clarify",
        "speckit-constitution",
        "speckit-converge",
        "speckit-implement",
        "speckit-specify",
        "speckit-tasks",
    ]
    assert (specify / "templates" / "spec-template.md").is_file()
    assert not (specify / "templates" / "vscode-settings.json").exists()
    assert (specify / "scripts" / "bash" / "common.sh").is_file()
    assert not (specify / "scripts" / "bash" / "markdown_sections.py").exists()
    assert not (specify / "scripts" / "powershell").exists()
    assert (specify / "workflows" / "speckit" / "workflow.yml").is_file()
    assert (specify / "memory" / "constitution.md").is_file()
    assert "feature.json" in (specify / ".gitignore").read_text(encoding="utf-8")
    for path in (specify / "templates").iterdir():
        assert "__SPECKIT_COMMAND_" not in path.read_text(encoding="utf-8")

    state = json.loads((tmp_path / CORE_STATE_FILE).read_text(encoding="utf-8"))
    assert state["source"] == SOURCE
    assert state["engine"] == f"uvx --from {SOURCE} speckit"
    assert state["script"] == "sh"
    assert result.constitution_created
    assert TASKS_SKILL in result.written
    assert (specify / "core.manifest.json").is_file()


def test_installed_workflow_loads(tmp_path: Path) -> None:
    from specify_cli.workflows.engine import WorkflowEngine

    _install(tmp_path)

    assert WorkflowEngine(tmp_path).load_workflow("speckit").id == "speckit"


def test_python_variant_includes_platform_shell_scripts(tmp_path: Path) -> None:
    _install(tmp_path, "py")

    platform_dir = "powershell" if os.name == "nt" else "bash"
    assert (tmp_path / ".specify" / "scripts" / "python").is_dir()
    assert (tmp_path / ".specify" / "scripts" / platform_dir).is_dir()
    skill = (tmp_path / ".specify" / "skills" / "speckit-specify" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert ".specify/scripts/python/" in skill


def test_reinstall_is_idempotent_and_preserves_user_edits(tmp_path: Path) -> None:
    _install(tmp_path)
    constitution = tmp_path / ".specify" / "memory" / "constitution.md"
    constitution.write_text("my constitution", encoding="utf-8")
    skill = tmp_path / TASKS_SKILL
    skill.write_text("edited", encoding="utf-8")

    result = _install(tmp_path)

    assert result.written == []
    assert result.preserved == [TASKS_SKILL]
    assert skill.read_text(encoding="utf-8") == "edited"
    assert constitution.read_text(encoding="utf-8") == "my constitution"
    assert not result.constitution_created
    assert core_status(tmp_path).modified == [TASKS_SKILL]


def test_force_overwrites_user_edits(tmp_path: Path) -> None:
    _install(tmp_path)
    (tmp_path / TASKS_SKILL).write_text("edited", encoding="utf-8")

    result = _install(tmp_path, force=True)

    assert result.written == [TASKS_SKILL]
    assert core_status(tmp_path).modified == []


def test_untracked_existing_file_is_skipped_unless_forced(tmp_path: Path) -> None:
    existing = tmp_path / TASKS_SKILL
    existing.parent.mkdir(parents=True)
    existing.write_text("mine", encoding="utf-8")

    result = _install(tmp_path)
    assert TASKS_SKILL in result.skipped
    assert existing.read_text(encoding="utf-8") == "mine"

    forced = _install(tmp_path, force=True)
    assert TASKS_SKILL in forced.written
    assert existing.read_text(encoding="utf-8") != "mine"


def test_switching_script_variant_removes_stale_unmodified_files(tmp_path: Path) -> None:
    _install(tmp_path, "sh")
    common = tmp_path / ".specify" / "scripts" / "bash" / "common.sh"
    common.write_text("customized", encoding="utf-8")

    result = _install(tmp_path, "ps")

    assert ".specify/scripts/bash/common.sh" in result.stale_preserved
    assert ".specify/scripts/bash/setup-tasks.sh" in result.removed
    assert common.read_text(encoding="utf-8") == "customized"
    assert not (tmp_path / ".specify" / "scripts" / "bash" / "setup-tasks.sh").exists()
    assert (tmp_path / ".specify" / "scripts" / "powershell" / "common.ps1").is_file()
    assert ".specify/scripts/bash/common.sh" not in core_status(tmp_path).modified


def test_forced_refresh_does_not_follow_a_replaced_stale_directory(tmp_path: Path) -> None:
    if not _can_symlink(tmp_path):
        pytest.skip("symlinks unavailable")
    project = tmp_path / "project"
    project.mkdir()
    _install(project, "sh")
    scripts = project / ".specify" / "scripts" / "bash"
    outside = tmp_path / "outside"
    scripts.rename(outside)
    scripts.symlink_to(outside, target_is_directory=True)

    assert ".specify/scripts/bash/common.sh" in core_status(project).modified
    result = _install(project, "ps", force=True)

    assert ".specify/scripts/bash/common.sh" in result.stale_preserved
    assert (outside / "common.sh").is_file()


def test_status_reports_missing_and_uninstalled(tmp_path: Path) -> None:
    assert not core_status(tmp_path).installed

    _install(tmp_path)
    (tmp_path / TASKS_SKILL).unlink()
    status = core_status(tmp_path)

    assert status.installed
    assert status.source == SOURCE
    assert status.script_type == "sh"
    assert status.missing == [TASKS_SKILL]


def test_uninstall_keeps_memory_runs_and_modified_files(tmp_path: Path) -> None:
    _install(tmp_path)
    (tmp_path / TASKS_SKILL).write_text("edited", encoding="utf-8")
    run_state = tmp_path / ".specify" / "workflows" / "runs" / "r1" / "state.json"
    run_state.parent.mkdir(parents=True)
    run_state.write_text("{}", encoding="utf-8")

    result = core_uninstall(tmp_path)

    assert result.preserved == [TASKS_SKILL]
    assert CORE_STATE_FILE in result.removed
    assert (tmp_path / TASKS_SKILL).exists()
    assert (tmp_path / ".specify" / "memory" / "constitution.md").exists()
    assert run_state.exists()
    assert not (tmp_path / ".specify" / "templates").exists()
    assert not (tmp_path / ".specify" / "core.manifest.json").exists()
    assert (tmp_path / LOCK_FILE).is_file()
    assert not core_status(tmp_path).installed


def test_uninstall_force_removes_modified_files(tmp_path: Path) -> None:
    _install(tmp_path)
    (tmp_path / TASKS_SKILL).write_text("edited", encoding="utf-8")

    result = core_uninstall(tmp_path, force=True)

    assert result.preserved == []
    assert not (tmp_path / ".specify" / "skills").exists()


def test_uninstall_without_install_fails(tmp_path: Path) -> None:
    with pytest.raises(CoreInstallError, match="not installed"):
        core_uninstall(tmp_path)


def test_install_rejects_missing_project_and_bad_inputs(tmp_path: Path) -> None:
    with pytest.raises(CoreInstallError, match="does not exist"):
        _install(tmp_path / "missing")
    with pytest.raises(CoreInstallError, match="Unknown script type"):
        _install(tmp_path, "bat")
    with pytest.raises(CoreInstallError):
        core_install(tmp_path, source="-x", script_type="sh")
    assert not (tmp_path / ".specify" / "core.json").exists()


def test_symlinked_managed_directory_is_never_written(tmp_path: Path) -> None:
    if not _can_symlink(tmp_path):
        pytest.skip("symlinks unavailable")
    outside = tmp_path / "outside"
    outside.mkdir()
    project = tmp_path / "project"
    (project / ".specify").mkdir(parents=True)
    (project / ".specify" / "skills").symlink_to(outside, target_is_directory=True)

    result = _install(project)

    assert TASKS_SKILL in result.skipped
    assert list(outside.iterdir()) == []


def test_plan_is_deterministic() -> None:
    first = plan_core_files("sh", version="1.0.0")
    second = plan_core_files("sh", version="1.0.0")

    assert first == second
    assert len({item.rel for item in first}) == len(first)
