"""Strict project policy and configuration bootstrap contracts."""

import json
import os
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from specify_cli import app
from specify_cli.file_helper import FileHelper, FileHelperError


def policy_module():
    from specify_cli import _file_policy

    return _file_policy


@pytest.mark.parametrize("operation", ["read_project_options", "project_files"])
def test_policy_translates_constructor_contract_failure(tmp_path, monkeypatch, operation):
    policy = policy_module()
    if operation == "project_files":
        monkeypatch.setattr(policy, "read_project_options", lambda _: {})

    def failed(*args, **kwargs):
        raise FileHelperError("root binding failed")

    monkeypatch.setattr(policy, "FileHelper", failed)
    with pytest.raises(policy.ProjectPolicyError, match="root binding failed") as raised:
        getattr(policy, operation)(tmp_path)
    assert isinstance(raised.value.__cause__, FileHelperError)


@pytest.mark.parametrize(
    ("operation", "failing_method"),
    [
        ("read_project_options", "read_text"),
        ("save_project_options", "overwrite_text"),
        ("preflight_init_root", "read_bytes"),
        ("prepare_init_root", "mkdir"),
    ],
)
@pytest.mark.parametrize("failure", [False, True])
def test_bootstrap_consumers_close_retained_helpers(
    tmp_path, monkeypatch, operation, failing_method, failure
):
    policy = policy_module()
    (tmp_path / ".specify").mkdir()
    (tmp_path / ".specify/init-options.json").write_text("{}")
    captured = []

    def owner(*args, **kwargs):
        files = FileHelper(*args, **kwargs)
        captured.append(files)
        return files

    def denied(*args, **kwargs):
        raise PermissionError("bootstrap access denied")

    monkeypatch.setattr(policy, "FileHelper", owner)
    if failure:
        monkeypatch.setattr(FileHelper, failing_method, denied)
    target = tmp_path / "missing/project" if operation.endswith("init_root") else tmp_path
    args = (target, {}) if operation == "save_project_options" else (target,)
    retained_error = None
    if failure:
        error_type = PermissionError if operation == "prepare_init_root" else policy.ProjectPolicyError
        with pytest.raises(error_type, match="bootstrap access denied") as raised:
            getattr(policy, operation)(*args)
        retained_error = raised.value
    else:
        getattr(policy, operation)(*args)
    assert len(captured) == 1
    assert not captured[0]._root_cleanup.alive
    if failure:
        assert retained_error is not None


@pytest.fixture
def symlinks(tmp_path):
    probe = tmp_path / "probe"
    try:
        probe.symlink_to(tmp_path, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlinks unavailable: {exc}")
    probe.unlink()


@pytest.mark.parametrize("options,allowed", [({}, False), ({"allow_symlinks": False}, False), ({"allow_symlinks": True}, True)])
def test_policy_is_literal_and_fresh(tmp_path, options, allowed):
    policy = policy_module()
    assert policy.project_files(tmp_path).allow_symlinks is False
    policy.save_project_options(tmp_path, options)
    files = policy.project_files(tmp_path)
    assert files.allow_symlinks is allowed
    policy.save_project_options(tmp_path, {"allow_symlinks": not allowed})
    assert policy.project_files(tmp_path).allow_symlinks is not allowed
    assert files.allow_symlinks is allowed


@pytest.mark.parametrize("value", ["true", "false", 0, 1, None, [], {}])
def test_invalid_policy_values(tmp_path, value):
    path = tmp_path / ".specify"
    path.mkdir()
    (path / "init-options.json").write_text(json.dumps({"allow_symlinks": value}))
    with pytest.raises(policy_module().ProjectPolicyError, match="boolean"):
        policy_module().project_files(tmp_path)


@pytest.mark.parametrize("document", [
    "{", "[]", "null", '"text"', "true", "1", "\xff",
    '{"custom": NaN}', '{"custom": Infinity}', '{"custom": -Infinity}',
])
def test_invalid_documents(tmp_path, document):
    path = tmp_path / ".specify"
    path.mkdir()
    (path / "init-options.json").write_bytes(document.encode("latin1"))
    with pytest.raises(policy_module().ProjectPolicyError, match="init-options.json"):
        policy_module().project_files(tmp_path)


@pytest.mark.parametrize("leaf,dangling", [(False, False), (False, True), (True, False), (True, True)])
def test_bootstrap_links_always_denied(tmp_path, symlinks, leaf, dangling):
    policy = policy_module()
    target = tmp_path / "target"
    if leaf:
        (tmp_path / ".specify").mkdir()
        if not dangling:
            target.write_text('{"allow_symlinks": true}')
        (tmp_path / ".specify/init-options.json").symlink_to(target)
    else:
        if not dangling:
            target.mkdir()
            (target / "init-options.json").write_text('{"allow_symlinks": true}')
        (tmp_path / ".specify").symlink_to(target, target_is_directory=True)
    with pytest.raises(policy.ProjectPolicyError, match="symlink"):
        policy.project_files(tmp_path)
    with pytest.raises(policy.ProjectPolicyError, match="symlink"):
        policy.save_project_options(tmp_path, {"allow_symlinks": True})


def test_permission_failure_is_not_missing(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError("permission denied")

    monkeypatch.setattr(FileHelper, "read_text", denied)
    with pytest.raises(policy_module().ProjectPolicyError, match="permission denied"):
        policy_module().project_files(tmp_path)


def test_configuration_directory_is_not_a_document(tmp_path):
    (tmp_path / ".specify/init-options.json").mkdir(parents=True)
    with pytest.raises(policy_module().ProjectPolicyError):
        policy_module().project_files(tmp_path)


def test_policy_root_alias_is_trusted(tmp_path, symlinks):
    root = tmp_path / "project"
    root.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    policy_module().save_project_options(alias, {"allow_symlinks": True})
    assert policy_module().project_files(alias).allow_symlinks is True


def test_project_commands_recheck_edits_and_render_json(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / ".specify/init-options.json"
    config.parent.mkdir()
    runner = CliRunner()
    config.write_text('{"allow_symlinks": false}')
    assert runner.invoke(app, ["workflow", "status", "--json"]).exit_code == 0
    config.write_text('{"allow_symlinks": "true"}')
    result = runner.invoke(app, ["workflow", "status", "--json"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "boolean" in json.loads(result.stderr)["error"]
    config.write_text('{"allow_symlinks": true}')
    assert runner.invoke(app, ["workflow", "status", "--json"]).exit_code == 0


@pytest.mark.parametrize("args", [["--help"], ["--version"], ["version", "--json"], ["core", "--help"]])
def test_projectless_commands_ignore_unrelated_invalid_policy(tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / ".specify/init-options.json"
    config.parent.mkdir()
    config.write_text("{")
    result = CliRunner().invoke(app, args)
    assert "init-options.json" not in result.output
    assert result.exit_code == 0


@pytest.mark.parametrize("args", [["--allow-symlinks"], ["workflow", "list", "--allow-symlinks"], ["workflow", "run", "x", "--allow-symlinks"]])
def test_option_is_init_only(args):
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2
    assert "No such option" in result.output


@pytest.mark.parametrize("args", [
    ["workflow", "status", "--json"], ["workflow", "resume", "missing", "--json"],
    ["workflow", "run", "missing", "--json"],
    ["workflow", "next", "missing", "--json"],
])
def test_policy_failures_use_json_error_surfaces(tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".specify").mkdir()
    (tmp_path / ".specify/init-options.json").write_text("{")
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1, result.exception
    assert result.stdout == ""
    assert "init-options.json" in json.loads(result.stderr)["error"]


def test_override_checks_selected_project_only(tmp_path, monkeypatch):
    project = tmp_path / "member"
    project.mkdir()
    policy_module().save_project_options(project, {"allow_symlinks": True})
    policy_module().save_project_options(tmp_path, {})
    (tmp_path / ".specify/init-options.json").write_text("{")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SPECIFY_INIT_DIR", "member")
    from specify_cli._project import resolve_specify_project_files

    assert resolve_specify_project_files().root == project.resolve()
    assert resolve_specify_project_files().allow_symlinks is True
    assert CliRunner().invoke(app, ["workflow", "status", "--json"]).exit_code == 0
    (project / ".specify/init-options.json").write_text('{"allow_symlinks": null}')
    result = CliRunner().invoke(app, ["workflow", "status", "--json"])
    assert result.exit_code == 1
    assert "boolean" in json.loads(result.stderr)["error"]


def test_no_new_ancestor_discovery(tmp_path, monkeypatch):
    policy_module().save_project_options(tmp_path, {"allow_symlinks": True})
    nested = tmp_path / "nested"
    nested.mkdir()
    monkeypatch.chdir(nested)
    monkeypatch.delenv("SPECIFY_INIT_DIR", raising=False)
    result = CliRunner().invoke(app, ["workflow", "status", "--json"])
    assert result.exit_code == 1
    assert "Not a Spec Kit project" in json.loads(result.stderr)["error"]


def test_direct_workflow_preflights_policy_without_requiring_project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    workflow = tmp_path / "local.yml"
    workflow.write_text(
        "workflow:\n  id: local\n  name: Local\n  version: 1.0.0\n"
        "steps:\n  - id: done\n    type: shell\n    run: echo done\n"
    )
    policy_module().save_project_options(tmp_path, {})
    (tmp_path / ".specify/init-options.json").write_text("{")
    result = CliRunner().invoke(app, ["workflow", "run", str(workflow), "--json"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "init-options.json" in json.loads(result.stderr)["error"]
    (tmp_path / ".specify/init-options.json").unlink()
    (tmp_path / ".specify").rmdir()
    result = CliRunner().invoke(app, ["workflow", "run", str(workflow), "--json"])
    assert result.exit_code == 0, result.output


def test_configuration_write_preserves_permissions_inode_and_hardlinks(tmp_path):
    policy_module().save_project_options(tmp_path, {"custom": "caf\u00e9"})
    config = tmp_path / ".specify/init-options.json"
    before = config.stat().st_ino
    config.chmod(0o600)
    os.link(config, tmp_path / "hardlink")
    policy_module().save_project_options(tmp_path, {"custom": "retained", "allow_symlinks": True})
    assert config.stat().st_ino == before
    assert json.loads((tmp_path / "hardlink").read_text())["allow_symlinks"] is True
    if os.name != "nt":
        assert config.stat().st_mode & 0o777 == 0o600


def test_write_permission_errors_are_explicit(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError("permission denied")

    monkeypatch.setattr(FileHelper, "overwrite_text", denied)
    with pytest.raises(policy_module().ProjectPolicyError, match="permission denied"):
        policy_module().save_project_options(tmp_path, {"allow_symlinks": False})


def test_new_configuration_respects_umask(tmp_path):
    previous = os.umask(0o077)
    try:
        policy_module().save_project_options(tmp_path, {})
    finally:
        os.umask(previous)
    if os.name != "nt":
        assert (tmp_path / ".specify/init-options.json").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("value", ["false", 1, None])
def test_invalid_write_policy_fails_before_creation(tmp_path, value):
    with pytest.raises(policy_module().ProjectPolicyError, match="boolean"):
        policy_module().save_project_options(tmp_path, {"allow_symlinks": value})
    assert not (tmp_path / ".specify").exists()


@pytest.mark.parametrize("value", [float("nan"), object()])
def test_unserializable_options_fail_before_creation(tmp_path, value):
    with pytest.raises(policy_module().ProjectPolicyError, match="Cannot encode"):
        policy_module().save_project_options(tmp_path, {"custom": value})
    assert not (tmp_path / ".specify").exists()


def _configuration_case(root, case):
    marker = root / ".specify"
    marker.mkdir()
    config = marker / "init-options.json"
    if case == "marker-link":
        target = root / "linked-config"
        marker.rename(target)
        (target / "init-options.json").write_text('{"allow_symlinks": true}')
        marker.symlink_to(target, target_is_directory=True)
    elif case in {"leaf-link", "dangling-link"}:
        target = root / "linked-options.json"
        if case == "leaf-link":
            target.write_text('{"allow_symlinks": true}')
        config.symlink_to(target)
    else:
        config.write_text(case)


@pytest.mark.parametrize("case", ["marker-link", "leaf-link", "dangling-link"])
def test_configuration_denial_precedes_observer_snapshot(tmp_path, symlinks, case):
    from specify_cli.core.file_changes import file_change_observer

    _configuration_case(tmp_path, case)
    observer = Mock()
    token = file_change_observer.set(observer)
    try:
        with pytest.raises(policy_module().ProjectPolicyError, match="symlink"):
            policy_module().save_project_options(tmp_path, {"allow_symlinks": True})
    finally:
        file_change_observer.reset(token)
    observer.assert_not_called()


def test_configuration_observer_surrounds_actual_write(tmp_path):
    from specify_cli.core.file_changes import file_change_observer

    original = {"allow_symlinks": True, "custom": "retained"}
    replacement = {"allow_symlinks": False, "custom": "retained"}
    policy_module().save_project_options(tmp_path, original)
    seen = []

    def observe(path, before, removal=False):
        seen.append((path, before, json.loads(path.read_text())))

    token = file_change_observer.set(observe)
    try:
        policy_module().save_project_options(tmp_path, replacement)
    finally:
        file_change_observer.reset(token)
    destination = tmp_path / ".specify/init-options.json"
    assert seen == [(destination, True, original), (destination, False, replacement)]


@pytest.fixture
def normalized_parent_traversal(monkeypatch):
    """Model Windows existence/resolution folding '..' before filesystem access."""
    exists = Path.exists
    resolve = Path.resolve

    def normalized_exists(path):
        if ".." in path.parts:
            path = resolve(path, strict=False)
        return exists(path)

    def normalized_resolve(path, strict=False):
        if ".." in path.parts:
            path = resolve(path, strict=False)
        return resolve(path, strict=strict)

    monkeypatch.setattr(Path, "exists", normalized_exists)
    monkeypatch.setattr(Path, "resolve", normalized_resolve)


@pytest.mark.parametrize("prefix_kind", ["missing", "file"])
@pytest.mark.parametrize("existing", [False, True])
def test_prepare_init_root_rejects_normalized_traversal(
    tmp_path, normalized_parent_traversal, prefix_kind, existing,
):
    target = tmp_path / "target"
    if existing:
        target.mkdir()
        (target / "retained").write_text("retained")
    prefix = tmp_path / "prefix"
    if prefix_kind == "file":
        prefix.write_text("retained")
    with pytest.raises(ValueError, match="Parent traversal"):
        policy_module().prepare_init_root(prefix / ".." / target.name)
    assert target.exists() is existing
    if existing:
        assert (target / "retained").read_text() == "retained"
