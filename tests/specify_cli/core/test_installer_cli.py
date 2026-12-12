"""Tests for ``speckit-install`` (global ``speckit-init`` Skill bootstrap)."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from specify_cli.core import installer_cli
from specify_cli.core import source as source_module
from specify_cli.core.installer_cli import PLACEHOLDER, app

SOURCE = "git+https://github.com/bigsmartben/spec-kit@0123456789abcdef"


def _skill(dest: Path) -> str:
    return (dest / "speckit-init" / "SKILL.md").read_text(encoding="utf-8")


def test_writes_skill_to_default_location(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(installer_cli.Path, "home", classmethod(lambda cls: tmp_path))

    result = CliRunner().invoke(app, ["--source", SOURCE])

    assert result.exit_code == 0, result.output
    content = _skill(tmp_path / ".agents" / "skills")
    assert PLACEHOLDER not in content
    assert f"uvx --from {SOURCE} speckit" in content
    meta = yaml.safe_load(content.split("---")[1])
    assert meta["name"] == "speckit-init"
    assert meta["metadata"]["pinned-source"] == SOURCE


def test_dest_option_and_resolved_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commit = "0123456789abcdef0123456789abcdef01234567"
    monkeypatch.setattr(
        source_module,
        "read_direct_url",
        lambda: {"url": "https://github.com/o/r", "vcs_info": {"vcs": "git", "commit_id": commit}},
    )

    result = CliRunner().invoke(app, ["--dest", str(tmp_path / "skills")])

    assert result.exit_code == 0, result.output
    assert f"git+https://github.com/o/r@{commit}" in _skill(tmp_path / "skills")


def test_rerun_upgrades_skill(tmp_path: Path) -> None:
    runner = CliRunner()
    runner.invoke(app, ["--dest", str(tmp_path), "--source", "git+https://h/r@aaaaaaa"])

    result = runner.invoke(app, ["--dest", str(tmp_path), "--source", "git+https://h/r@bbbbbbb"])

    assert result.exit_code == 0, result.output
    assert "@bbbbbbb" in _skill(tmp_path)
    assert "@aaaaaaa" not in _skill(tmp_path)


def test_fails_without_resolvable_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(source_module, "read_direct_url", lambda: None)

    result = CliRunner().invoke(app, ["--dest", str(tmp_path)])

    assert result.exit_code == 1
    assert "--source" in result.output
    assert not (tmp_path / "speckit-init").exists()


def test_never_touches_current_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)

    result = CliRunner().invoke(app, ["--dest", str(tmp_path / "skills"), "--source", SOURCE])

    assert result.exit_code == 0, result.output
    assert list(project.iterdir()) == []


@pytest.mark.skipif(os.name == "nt", reason="POSIX mode and umask semantics")
def test_global_skill_install_respects_umask(tmp_path: Path) -> None:
    previous = os.umask(0o077)
    try:
        install = installer_cli.install_init_skill(tmp_path, SOURCE)
    finally:
        os.umask(previous)
    assert stat.S_IMODE(install.path.stat().st_mode) == 0o600
