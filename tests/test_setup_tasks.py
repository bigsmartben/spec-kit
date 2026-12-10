"""Tests for setup-tasks.{sh,ps1} template resolution and feature resolution."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.conftest import requires_bash

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COMMON_SH = PROJECT_ROOT / "scripts" / "bash" / "common.sh"
SETUP_TASKS_SH = PROJECT_ROOT / "scripts" / "bash" / "setup-tasks.sh"
CHECK_PREREQ_SH = PROJECT_ROOT / "scripts" / "bash" / "check-prerequisites.sh"
COMMON_PS = PROJECT_ROOT / "scripts" / "powershell" / "common.ps1"
SETUP_TASKS_PS = PROJECT_ROOT / "scripts" / "powershell" / "setup-tasks.ps1"
CHECK_PREREQ_PS = PROJECT_ROOT / "scripts" / "powershell" / "check-prerequisites.ps1"
TASKS_TEMPLATE = PROJECT_ROOT / "templates" / "tasks-template.md"

HAS_PWSH = shutil.which("pwsh") is not None
_WINDOWS_POWERSHELL = (shutil.which("powershell.exe") or shutil.which("powershell")) if os.name == "nt" else None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _install_bash_scripts(repo: Path) -> None:
    d = repo / ".specify" / "scripts" / "bash"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(COMMON_SH, d / "common.sh")
    shutil.copy(SETUP_TASKS_SH, d / "setup-tasks.sh")
    shutil.copy(CHECK_PREREQ_SH, d / "check-prerequisites.sh")


def _install_ps_scripts(repo: Path) -> None:
    d = repo / ".specify" / "scripts" / "powershell"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(COMMON_PS, d / "common.ps1")
    shutil.copy(SETUP_TASKS_PS, d / "setup-tasks.ps1")
    shutil.copy(CHECK_PREREQ_PS, d / "check-prerequisites.ps1")


def _install_core_tasks_template(repo: Path) -> None:
    """Copy the real tasks-template.md into the core template location."""
    tdir = repo / ".specify" / "templates"
    tdir.mkdir(parents=True, exist_ok=True)
    shutil.copy(TASKS_TEMPLATE, tdir / "tasks-template.md")


def _write_feature_json(
    repo: Path, feature_directory: str = "specs/001-my-feature"
) -> None:
    (repo / ".specify" / "feature.json").write_text(
        json.dumps({"feature_directory": feature_directory}),
        encoding="utf-8",
    )


def _minimal_feature(repo: Path) -> Path:
    """
    Create a numbered branch-style feature with the frozen Specify contract so
    all prerequisite checks in setup-tasks pass.
    Returns the feature directory path.
    """
    feat = repo / "specs" / "001-my-feature"
    feat.mkdir(parents=True, exist_ok=True)
    (feat / "spec.md").write_text("# spec\n", encoding="utf-8")
    (feat / "prototype.html").write_text("<!doctype html>\n", encoding="utf-8")
    (feat / "quickstart.md").write_text("# UAT\n", encoding="utf-8")
    _write_feature_json(repo)
    return feat


def _write_integration_state(repo: Path, integration: str = "claude", separator: str = "-") -> None:
    specify_dir = repo / ".specify"
    specify_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "integration": integration,
        "default_integration": integration,
        "installed_integrations": [integration],
        "integration_settings": {
            integration: {
                "invoke_separator": separator,
            },
        },
    }
    (specify_dir / "integration.json").write_text(
        json.dumps(state),
        encoding="utf-8",
    )


def _clean_env() -> dict[str, str]:
    """
    Return os.environ with all SPECIFY_* variables stripped so the scripts
    rely purely on feature.json and on-disk feature directories set up by each fixture.
    """
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("SPECIFY_"):
            env.pop(key)
    return env


def _run_bash_format_command(repo: Path, command_name: str) -> subprocess.CompletedProcess:
    script = repo / ".specify" / "scripts" / "bash" / "common.sh"
    return subprocess.run(
        ["bash", "-c", 'source "$1"; format_speckit_command "$2" "$PWD"', "bash", str(script), command_name],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )


def _powershell_literal(value: str | Path) -> str:
    """Quote a value for PowerShell source passed to -Command."""
    return "'" + str(value).replace("'", "''") + "'"


def _run_powershell_format_command(repo: Path, command_name: str) -> subprocess.CompletedProcess:
    script = repo / ".specify" / "scripts" / "powershell" / "common.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL
    return subprocess.run(
        [
            exe,
            "-NoProfile",
            "-Command",
            '& { param($common, $commandName) . $common; Format-SpecKitCommand -CommandName $commandName -RepoRoot (Get-Location).Path } '
            f"{_powershell_literal(script)} {_powershell_literal(command_name)}",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )


def _run_powershell_json_utf8(repo: Path) -> subprocess.CompletedProcess:
    """Run setup-tasks.ps1 -Json with a process-local UTF-8 stdout encoding."""
    script = repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL
    return subprocess.run(
        [
            exe,
            "-NoProfile",
            "-Command",
            (
                "& { param($scriptPath) "
                "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
                "& $scriptPath -Json; "
                "$scriptSucceeded = $?; "
                "$scriptExitCode = $LASTEXITCODE; "
                "if ($scriptSucceeded) { exit 0 }; "
                "if ($null -ne $scriptExitCode -and $scriptExitCode -ne 0) { exit $scriptExitCode }; "
                "exit 1 } "
                f"{_powershell_literal(script)}"
            ),
        ],
        cwd=repo,
        capture_output=True,
        encoding="utf-8",
        check=False,
        env=_clean_env(),
    )


def _git_init(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "init", "-q"], cwd=repo, check=True
    )


# ---------------------------------------------------------------------------
# Shared fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def tasks_repo(tmp_path: Path) -> Path:
    """
    A minimal repo with:
      - git initialised on a numbered branch (001-my-feature)
      - core tasks-template.md in place
      - both bash and PowerShell scripts installed
    """
    repo = tmp_path / "proj"
    repo.mkdir()
    _git_init(repo)

    # Keep a numbered branch name in this repo fixture; setup-tasks now resolves
    # feature directories from repository state rather than validating git branches.
    subprocess.run(
        ["git", "checkout", "-q", "-b", "001-my-feature"],
        cwd=repo,
        check=True,
    )

    (repo / ".specify").mkdir()
    _install_core_tasks_template(repo)
    _install_bash_scripts(repo)
    _install_ps_scripts(repo)
    return repo


@pytest.fixture(params=["pwsh", "windows-powershell"])
def powershell_command_engine(request, monkeypatch) -> None:
    """Exercise both supported engines rather than always preferring Core."""
    exe = shutil.which("pwsh") if request.param == "pwsh" else _WINDOWS_POWERSHELL
    if exe is None:
        pytest.skip(f"{request.param} not available")
    monkeypatch.setitem(globals(), "HAS_PWSH", False)
    monkeypatch.setitem(globals(), "_WINDOWS_POWERSHELL", exe)


@pytest.fixture(params=["project with spaces", "project's", "project's files"])
def powershell_command_repo(powershell_command_engine, tasks_repo: Path, request) -> Path:
    """Put special characters in the script path, above the installed scripts."""
    return tasks_repo.rename(tasks_repo.with_name(request.param))


# ===========================================================================
# BASH TESTS
# ===========================================================================

@requires_bash
def test_setup_tasks_bash_core_template_resolved(tasks_repo: Path) -> None:
    """
    When the core tasks-template.md is present and all prerequisites are met,
    setup-tasks.sh --json should exit 0 and return an absolute, existing
    TASKS_TEMPLATE path pointing to the core template.
    """
    _minimal_feature(tasks_repo)
    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 0, result.stderr + result.stdout

    data = json.loads(result.stdout)
    tasks_tmpl = Path(data["TASKS_TEMPLATE"])
    assert tasks_tmpl.is_absolute(), "TASKS_TEMPLATE must be an absolute path"
    assert tasks_tmpl.is_file(), "TASKS_TEMPLATE must point to an existing file"
    assert tasks_tmpl.name == "tasks-template.md"


@requires_bash
def test_setup_tasks_bash_override_wins(tasks_repo: Path) -> None:
    """
    When an override exists at .specify/templates/overrides/tasks-template.md,
    setup-tasks.sh --json must return the override path, not the core path.
    """
    _minimal_feature(tasks_repo)

    # Create the override
    overrides_dir = tasks_repo / ".specify" / "templates" / "overrides"
    overrides_dir.mkdir(parents=True, exist_ok=True)
    override_file = overrides_dir / "tasks-template.md"
    override_file.write_text("# override tasks template\n", encoding="utf-8")

    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 0, result.stderr + result.stdout

    data = json.loads(result.stdout)
    tasks_tmpl = Path(data["TASKS_TEMPLATE"])
    assert tasks_tmpl.is_absolute(), "TASKS_TEMPLATE must be an absolute path"
    assert tasks_tmpl.is_file(), "TASKS_TEMPLATE must point to an existing file"
    # The resolved path must be inside the overrides directory
    assert "overrides" in tasks_tmpl.parts, (
        f"Expected override path but got: {tasks_tmpl}"
    )


@requires_bash
def test_setup_tasks_bash_missing_template_errors(tasks_repo: Path) -> None:
    """
    When tasks-template.md is absent from all locations, setup-tasks.sh must
    exit non-zero and print a helpful ERROR message to stderr.
    """
    _minimal_feature(tasks_repo)

    # Remove the core template so no template exists anywhere
    core = tasks_repo / ".specify" / "templates" / "tasks-template.md"
    core.unlink()

    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 1
    assert "ERROR" in result.stderr
    assert "tasks-template" in result.stderr
    assert "run the speckit-init skill to install Spec Kit Core" in result.stderr
    assert "specify init" not in result.stderr


def _install_ignored_preset_and_extension_templates(repo: Path) -> None:
    """Create legacy preset/extension layers that Core resolution must ignore."""
    specify = repo / ".specify"
    for root in ("presets", "extensions"):
        layer = specify / root / f"legacy-{root}" / "templates"
        layer.mkdir(parents=True, exist_ok=True)
        (layer / "tasks-template.md").write_text(f"# {root} tasks template\n", encoding="utf-8")
        (specify / root / ".registry").write_text("{not json", encoding="utf-8")


@requires_bash
def test_setup_tasks_bash_ignores_preset_and_extension_templates(tasks_repo: Path) -> None:
    _minimal_feature(tasks_repo)
    _install_ignored_preset_and_extension_templates(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 0, result.stderr + result.stdout
    data = json.loads(result.stdout)
    assert Path(data["TASKS_TEMPLATE"]).name == "tasks-template.md"
    assert Path(data["TASKS_TEMPLATE"]).parent.name == "templates"
    assert data["TASKS_TEMPLATE_CONTENT"] == TASKS_TEMPLATE.read_text(encoding="utf-8")


@requires_bash
@pytest.mark.parametrize(
    ("command_name", "expected"),
    [
        ("specify", "speckit-specify"),
        ("speckit.tasks", "speckit-tasks"),
        ("/speckit.specify", "speckit-specify"),
        ("speckit-git.commit", "speckit-git-commit"),
        ("speckit.jira.sync-status", "speckit-jira-sync-status"),
    ],
)
def test_bash_command_hint_uses_neutral_skill_name(
    tasks_repo: Path, command_name: str, expected: str
) -> None:
    # Legacy integration state must not influence the neutral Skill name.
    _write_integration_state(tasks_repo, "copilot", ".")

    result = _run_bash_format_command(tasks_repo, command_name)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected


@requires_bash
def test_setup_tasks_bash_uses_skill_name_in_specify_hint(tasks_repo: Path) -> None:
    _write_integration_state(tasks_repo, "copilot", ".")
    feat = tasks_repo / "specs" / "001-my-feature"
    feat.mkdir(parents=True, exist_ok=True)
    (feat / "spec.md").write_text("# spec\n", encoding="utf-8")
    _write_feature_json(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode != 0
    assert "Run speckit-specify first" in result.stderr
    assert "/speckit" not in result.stderr


@requires_bash
def test_check_prerequisites_bash_uses_skill_name_in_tasks_hint(
    tasks_repo: Path,
) -> None:
    _write_integration_state(tasks_repo, "claude", "-")
    _minimal_feature(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "bash" / "check-prerequisites.sh"

    result = subprocess.run(
        ["bash", str(script), "--require-tasks"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode != 0
    assert "Run speckit-tasks first" in result.stderr
    assert "/speckit" not in result.stderr


@requires_bash
def test_setup_tasks_bash_passes_custom_branch_when_feature_json_valid(
    tasks_repo: Path,
) -> None:
    """
    On a non-standard branch, setup-tasks.sh must succeed when feature.json
    pins a valid FEATURE_DIR (branch validation should be skipped).
    """
    subprocess.run(
        ["git", "checkout", "-q", "-b", "feature/custom-branch"],
        cwd=tasks_repo,
        check=True,
    )

    feat = tasks_repo / "specs" / "001-my-feature"
    feat.mkdir(parents=True, exist_ok=True)
    (feat / "spec.md").write_text("# spec\n", encoding="utf-8")
    (feat / "prototype.html").write_text("<!doctype html>\n", encoding="utf-8")
    (feat / "quickstart.md").write_text("# UAT\n", encoding="utf-8")
    _write_feature_json(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 0, result.stderr + result.stdout


@requires_bash
def test_setup_tasks_bash_errors_without_feature_context(
    tasks_repo: Path,
) -> None:
    """Without feature.json or SPECIFY_FEATURE_DIRECTORY, setup-tasks.sh must error."""
    main_feat = tasks_repo / "specs" / "main"
    main_feat.mkdir(parents=True, exist_ok=True)
    (main_feat / "spec.md").write_text("# spec\n", encoding="utf-8")

    script = tasks_repo / ".specify" / "scripts" / "bash" / "setup-tasks.sh"

    result = subprocess.run(
        ["bash", str(script), "--json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode != 0
    assert "Feature directory not found" in result.stderr

# ===========================================================================
# POWERSHELL TESTS
# ===========================================================================

@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_core_template_resolved(tasks_repo: Path) -> None:
    """
    When the core tasks-template.md is present and all prerequisites are met,
    setup-tasks.ps1 -Json should exit 0 and return an absolute, existing
    TASKS_TEMPLATE path.
    """
    _minimal_feature(tasks_repo)

    result = _run_powershell_json_utf8(tasks_repo)

    assert result.returncode == 0, result.stderr + result.stdout

    data = json.loads(result.stdout)
    tasks_tmpl = Path(data["TASKS_TEMPLATE"])
    assert tasks_tmpl.is_absolute(), "TASKS_TEMPLATE must be an absolute path"
    assert tasks_tmpl.is_file(), "TASKS_TEMPLATE must point to an existing file"
    assert tasks_tmpl.name == "tasks-template.md"


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_override_wins(tasks_repo: Path) -> None:
    """
    When an override exists at .specify/templates/overrides/tasks-template.md,
    setup-tasks.ps1 -Json must return the override path, not the core path.
    """
    _minimal_feature(tasks_repo)

    overrides_dir = tasks_repo / ".specify" / "templates" / "overrides"
    overrides_dir.mkdir(parents=True, exist_ok=True)
    override_file = overrides_dir / "tasks-template.md"
    override_file.write_text("# override tasks template\n", encoding="utf-8")

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL

    result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script), "-Json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 0, result.stderr + result.stdout

    data = json.loads(result.stdout)
    tasks_tmpl = Path(data["TASKS_TEMPLATE"])
    assert tasks_tmpl.is_absolute(), "TASKS_TEMPLATE must be an absolute path"
    assert tasks_tmpl.is_file(), "TASKS_TEMPLATE must point to an existing file"
    assert "overrides" in tasks_tmpl.parts, (
        f"Expected override path but got: {tasks_tmpl}"
    )


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_missing_template_errors(tasks_repo: Path) -> None:
    """
    When tasks-template.md is absent from all locations, setup-tasks.ps1 must
    exit non-zero and write a helpful error to stderr.
    """
    _minimal_feature(tasks_repo)

    core = tasks_repo / ".specify" / "templates" / "tasks-template.md"
    core.unlink()

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL

    result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script), "-Json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 1
    assert "tasks-template" in result.stderr.lower() or "tasks-template" in result.stdout.lower()
    assert "run the speckit-init skill to install Spec Kit Core" in result.stderr
    assert "specify init" not in result.stderr


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_ignores_preset_and_extension_templates(tasks_repo: Path) -> None:
    _minimal_feature(tasks_repo)
    _install_ignored_preset_and_extension_templates(tasks_repo)

    result = _run_powershell_json_utf8(tasks_repo)

    assert result.returncode == 0, result.stderr + result.stdout
    data = json.loads(result.stdout)
    assert Path(data["TASKS_TEMPLATE"]) == tasks_repo / ".specify" / "templates" / "tasks-template.md"
    assert data["TASKS_TEMPLATE_CONTENT"] == TASKS_TEMPLATE.read_text(encoding="utf-8")


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
@pytest.mark.parametrize(
    ("command_name", "expected"),
    [
        ("specify", "speckit-specify"),
        ("speckit.tasks", "speckit-tasks"),
        ("/speckit.specify", "speckit-specify"),
        ("speckit-git.commit", "speckit-git-commit"),
        ("speckit.jira.sync-status", "speckit-jira-sync-status"),
    ],
)
def test_powershell_command_hint_uses_neutral_skill_name(
    tasks_repo: Path, command_name: str, expected: str
) -> None:
    # Legacy integration state must not influence the neutral Skill name.
    _write_integration_state(tasks_repo, "copilot", ".")

    result = _run_powershell_format_command(tasks_repo, command_name)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_text_output_lists_available_docs(tasks_repo: Path) -> None:
    """Text mode must print a status line per document, like the bash/Python twins.

    `Test-FileExists` / `Test-DirHasFiles` report their line with `Write-Output`
    and ALSO `return $true/$false`, both on the Success stream. Piping the whole
    call to `| Out-Null` discarded the boolean AND the report line, so
    `AVAILABLE_DOCS:` was emitted with nothing under it.
    """
    _minimal_feature(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL

    result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script)],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert result.returncode == 0, result.stderr + result.stdout
    assert "AVAILABLE_DOCS:" in result.stdout
    for doc in ("spec.md", "prototype.html", "quickstart.md"):
        assert doc in result.stdout, (doc, result.stdout)
    normalized = result.stdout.replace("\r\n", "\n")
    assert "[OK] spec.md" in normalized, normalized
    assert "[OK] prototype.html" in normalized, normalized


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_handles_literal_bracketed_feature_directory(
    tasks_repo: Path,
) -> None:
    """Feature paths containing brackets must not be treated as wildcards."""
    feature_name = "001-my-feature [v2]"
    feat = tasks_repo / "specs" / feature_name
    feat.mkdir(parents=True)
    (feat / "spec.md").write_text("# spec\n", encoding="utf-8")
    (feat / "prototype.html").write_text("<!doctype html>\n", encoding="utf-8")
    (feat / "quickstart.md").write_text("# quickstart\n", encoding="utf-8")
    _write_feature_json(tasks_repo, f"specs/{feature_name}")

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL
    json_result = _run_powershell_json_utf8(tasks_repo)
    text_result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script)],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    assert json_result.returncode == 0, json_result.stderr + json_result.stdout
    data = json.loads(json_result.stdout)
    assert Path(data["FEATURE_DIR"]) == feat
    assert "[UAT]" in data["TASKS_TEMPLATE_CONTENT"]
    assert data["AVAILABLE_DOCS"] == [
        "spec.md",
        "prototype.html",
        "quickstart.md",
    ]
    assert text_result.returncode == 0, text_result.stderr + text_result.stdout
    for document in ("spec.md", "prototype.html", "quickstart.md"):
        assert f"[OK] {document}" in text_result.stdout, text_result.stdout


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_does_not_match_wildcard_shaped_neighbor(
    tasks_repo: Path,
) -> None:
    """A bracketed feature path must not accept a neighboring feature's plan."""
    feature_name = "001-my-feature [v2]"
    neighbor = tasks_repo / "specs" / "001-my-feature v"
    neighbor.mkdir(parents=True)
    (neighbor / "spec.md").write_text("# neighbor spec\n", encoding="utf-8")
    (neighbor / "prototype.html").write_text("<!doctype html>\n", encoding="utf-8")
    (neighbor / "quickstart.md").write_text("# neighbor UAT\n", encoding="utf-8")
    _write_feature_json(tasks_repo, f"specs/{feature_name}")

    result = _run_powershell_json_utf8(tasks_repo)

    assert result.returncode == 1
    assert "spec.md not found" in result.stderr


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_uses_skill_name_in_specify_hint(tasks_repo: Path) -> None:
    _write_integration_state(tasks_repo, "copilot", ".")
    feat = tasks_repo / "specs" / "001-my-feature"
    feat.mkdir(parents=True, exist_ok=True)
    (feat / "spec.md").write_text("# spec\n", encoding="utf-8")
    _write_feature_json(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL

    result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script), "-Json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    output = result.stderr + result.stdout
    assert result.returncode != 0
    assert "Run speckit-specify first" in output
    assert "/speckit" not in output


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_check_prerequisites_ps_uses_skill_name_in_tasks_hint(
    tasks_repo: Path,
) -> None:
    _write_integration_state(tasks_repo, "claude", "-")
    _minimal_feature(tasks_repo)

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "check-prerequisites.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL

    result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script), "-RequireTasks"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    output = result.stderr + result.stdout
    assert result.returncode != 0
    assert "Run speckit-tasks first" in output
    assert "/speckit" not in output


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_passes_custom_branch_when_feature_json_valid(
    tasks_repo: Path,
) -> None:
    """
    On a non-standard branch, setup-tasks.ps1 must succeed when feature.json
    pins a valid FEATURE_DIR (branch validation should be skipped).
    """
    subprocess.run(
        ["git", "checkout", "-q", "-b", "feature/custom-branch"],
        cwd=tasks_repo,
        check=True,
    )

    feat = tasks_repo / "specs" / "001-my-feature"
    feat.mkdir(parents=True, exist_ok=True)
    (feat / "spec.md").write_text("# spec\n", encoding="utf-8")
    (feat / "prototype.html").write_text("<!doctype html>\n", encoding="utf-8")
    (feat / "quickstart.md").write_text("# UAT\n", encoding="utf-8")
    _write_feature_json(tasks_repo)

    result = _run_powershell_json_utf8(tasks_repo)

    assert result.returncode == 0, result.stderr + result.stdout


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_setup_tasks_ps_errors_without_feature_context(
    tasks_repo: Path,
) -> None:
    """Without feature.json or SPECIFY_FEATURE_DIRECTORY, setup-tasks.ps1 must error."""
    main_feat = tasks_repo / "specs" / "main"
    main_feat.mkdir(parents=True, exist_ok=True)
    (main_feat / "spec.md").write_text("# spec\n", encoding="utf-8")

    script = tasks_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL

    result = subprocess.run(
        [exe, "-NoProfile", "-File", str(script), "-Json"],
        cwd=tasks_repo,
        capture_output=True,
        text=True,
        check=False,
        env=_clean_env(),
    )

    output = result.stderr + result.stdout
    assert result.returncode != 0
    assert "Feature directory not found" in output


# ---------------------------------------------------------------------------
# Directory non-emptiness parity: a dir whose only contents are subdirectories
# (e.g. contracts/v1/openapi.yaml) must count as non-empty in both shells.
# ---------------------------------------------------------------------------

def _run_bash_check_dir(repo: Path, target: Path) -> subprocess.CompletedProcess:
    script = repo / ".specify" / "scripts" / "bash" / "common.sh"
    return subprocess.run(
        ["bash", "-c", 'source "$1"; check_dir "$2" "contracts/"', "bash", str(script), str(target)],
        # check_dir echoes the non-ASCII markers ✓/✗; decode UTF-8 explicitly so
        # the result does not depend on the platform locale (e.g. cp1252 on Windows).
        cwd=repo, capture_output=True, text=True, encoding="utf-8", check=False, env=_clean_env(),
    )


def _run_powershell_test_dir(repo: Path, target: Path) -> subprocess.CompletedProcess:
    script = repo / ".specify" / "scripts" / "powershell" / "common.ps1"
    exe = "pwsh" if HAS_PWSH else _WINDOWS_POWERSHELL
    return subprocess.run(
        [exe, "-NoProfile", "-Command",
         '& { param($common, $dir) . $common; Test-DirHasFiles -Path $dir -Description "contracts/" } '
         f"{_powershell_literal(script)} {_powershell_literal(target)}"],
        cwd=repo, capture_output=True, text=True, encoding="utf-8", check=False, env=_clean_env(),
    )


@requires_bash
def test_check_dir_bash_counts_subdir_only_contracts(tasks_repo: Path) -> None:
    """bash check_dir treats a dir containing only subdirectories as non-empty."""
    contracts = tasks_repo / "contracts" / "v1"
    contracts.mkdir(parents=True)
    (contracts / "openapi.yaml").write_text("openapi: 3.0\n", encoding="utf-8")
    result = _run_bash_check_dir(tasks_repo, tasks_repo / "contracts")
    # check_dir always exits 0 (it echoes ✓/✗ instead of setting an exit code),
    # so the ✓ marker in stdout — not the return code — is what proves non-emptiness.
    assert "✓" in result.stdout and "✗" not in result.stdout, result.stderr + result.stdout


@pytest.mark.skipif(not (HAS_PWSH or _WINDOWS_POWERSHELL), reason="no PowerShell available")
def test_dir_has_files_ps_counts_subdir_only_contracts(tasks_repo: Path) -> None:
    """Test-DirHasFiles must match bash: a subdir-only dir counts as non-empty."""
    contracts = tasks_repo / "contracts" / "v1"
    contracts.mkdir(parents=True)
    (contracts / "openapi.yaml").write_text("openapi: 3.0\n", encoding="utf-8")
    result = _run_powershell_test_dir(tasks_repo, tasks_repo / "contracts")
    # Test-DirHasFiles returns a boolean and pwsh still exits 0 when it returns
    # $false, so the [OK] marker in stdout — not the return code — is what proves
    # non-emptiness.
    assert "[OK]" in result.stdout and "[FAIL]" not in result.stdout, result.stderr + result.stdout


def test_powershell_command_path_json(powershell_command_repo: Path) -> None:
    repo = powershell_command_repo
    feature = _minimal_feature(repo)

    result = _run_powershell_json_utf8(repo)

    assert result.returncode == 0, result.stderr + result.stdout
    data = json.loads(result.stdout)
    assert Path(data["FEATURE_DIR"]) == feature
    assert Path(data["TASKS_TEMPLATE"]) == repo / ".specify" / "templates" / "tasks-template.md"
    assert "[UAT]" in data["TASKS_TEMPLATE_CONTENT"]


def test_powershell_command_path_format(powershell_command_repo: Path) -> None:
    # These characters must survive as argument data, including in the second
    # interpolation, rather than being evaluated as PowerShell source.
    command_name = "owner's task $name; (draft) `value`"
    _write_integration_state(powershell_command_repo, "copilot", ".")

    result = _run_powershell_format_command(powershell_command_repo, command_name)

    assert result.returncode == 0, result.stderr + result.stdout
    assert result.stdout.strip() == f"speckit-{command_name}"


@pytest.mark.parametrize("state", ["populated", "empty", "missing"])
def test_powershell_command_path_dir(powershell_command_repo: Path, state: str) -> None:
    target = powershell_command_repo / "owner's contracts $draft"
    if state != "missing":
        target.mkdir()
    if state == "populated":
        (target / "v1").mkdir()

    result = _run_powershell_test_dir(powershell_command_repo, target)

    assert result.returncode == 0, result.stderr + result.stdout
    expected = ["[OK] contracts/", "True"] if state == "populated" else ["[FAIL] contracts/", "False"]
    assert [line.strip() for line in result.stdout.splitlines()] == expected


@pytest.mark.parametrize(
    ("script_end", "exit_code"),
    [("exit 0", 0), ("exit 37", 37), ("throw 'controlled failure'", 1)],
    ids=["success", "explicit-failure", "throw"],
)
def test_powershell_json_utf8_preserves_status(
    powershell_command_repo: Path, script_end: str, exit_code: int
) -> None:
    script = powershell_command_repo / ".specify" / "scripts" / "powershell" / "setup-tasks.ps1"
    # Windows PowerShell 5.1 requires a BOM to decode non-ASCII script source.
    script.write_text(
        "param([switch]$Json)\n"
        "if (-not $Json) { throw 'missing -Json' }\n"
        "Write-Output 'héllo ⚠️'\n"
        f"{script_end}\n",
        encoding="utf-8-sig",
    )

    result = _run_powershell_json_utf8(powershell_command_repo)

    assert result.returncode == exit_code, result.stderr + result.stdout
    assert result.stdout.strip() == "héllo ⚠️"
    if script_end.startswith("throw"):
        assert "controlled failure" in result.stderr


def test_powershell_command_path_missing_prototype(powershell_command_repo: Path) -> None:
    feature = _minimal_feature(powershell_command_repo)
    (feature / "prototype.html").unlink()

    result = _run_powershell_json_utf8(powershell_command_repo)

    assert result.returncode == 1, result.stderr + result.stdout
    assert "prototype.html not found" in result.stderr
    assert not result.stdout.strip()
