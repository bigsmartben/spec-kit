"""The installed script variants agree on the project/Core template boundary."""

from pathlib import Path

import pytest

from tests.conftest import HAS_BASH
from tests.parity_helpers import (
    HAS_POWERSHELL,
    WINDOWS_POWERSHELL,
    bash_cmd,
    install_scripts,
    json_stdout,
    make_repo,
    ps_cmd,
    py_cmd,
    run,
)

SCRIPT = "resolve-template"
TEMPLATE = "constitution-template"
CORE = "# Core\r\nCaf\u00e9\r\n\r\n"
OVERRIDE = "# Override\n\u65e5\u672c\u8a9e\n\n"


@pytest.fixture(params=[
    "python",
    pytest.param("bash", marks=pytest.mark.skipif(not HAS_BASH, reason="Bash unavailable")),
    pytest.param("powershell", marks=pytest.mark.skipif(
        not HAS_POWERSHELL, reason="PowerShell unavailable"
    )),
    pytest.param("windows-powershell", marks=pytest.mark.skipif(
        not WINDOWS_POWERSHELL, reason="Windows PowerShell unavailable"
    )),
])
def resolve(request, tmp_path: Path):
    repo = make_repo(tmp_path, "project [core]")
    install_scripts(repo, SCRIPT)
    templates = repo / ".specify" / "templates"
    templates.mkdir()

    def invoke(name: str):
        if request.param == "python":
            command = py_cmd(repo, SCRIPT, name, "--json")
        elif request.param == "bash":
            command = bash_cmd(repo, SCRIPT, name, "--json")
        else:
            command = ps_cmd(repo, SCRIPT, name, "-Json")
            if request.param == "windows-powershell":
                command[0] = WINDOWS_POWERSHELL
        return run(command, repo, timeout=30)

    return templates, invoke


@pytest.mark.parametrize("override", [None, OVERRIDE, ""])
def test_resolver_prefers_project_override_and_preserves_utf8(resolve, override):
    templates, invoke = resolve
    (templates / f"{TEMPLATE}.md").write_bytes(CORE.encode("utf-8"))
    if override is not None:
        directory = templates / "overrides"
        directory.mkdir()
        (directory / f"{TEMPLATE}.md").write_bytes(override.encode("utf-8"))

    result = invoke(TEMPLATE)

    assert result.returncode == 0, result.stderr
    assert json_stdout(result) == {
        "TEMPLATE_NAME": TEMPLATE,
        "TEMPLATE_CONTENT": CORE if override is None else override,
    }


def test_resolver_ignores_legacy_layers(resolve):
    templates, invoke = resolve
    for name in ("extensions", "presets"):
        layer = templates.parent / name
        legacy = layer / "example" / "templates"
        legacy.mkdir(parents=True)
        (legacy / f"{TEMPLATE}.md").write_text("# Legacy\n", encoding="utf-8")
        (layer / ".registry").write_text("not JSON", encoding="utf-8")

    core = templates / f"{TEMPLATE}.md"
    core.write_bytes(CORE.encode("utf-8"))
    result = invoke(TEMPLATE)
    assert result.returncode == 0, result.stderr
    assert json_stdout(result)["TEMPLATE_CONTENT"] == CORE
    core.unlink()
    result = invoke(TEMPLATE)
    assert result.returncode == 1
    assert result.stdout == ""
    assert f"Could not resolve required {TEMPLATE}" in result.stderr


@pytest.mark.parametrize("name", ["missing-template", "../outside"])
def test_resolver_reports_unavailable_or_invalid_template(resolve, name):
    templates, invoke = resolve
    (templates.parent / "outside.md").write_text("# Outside\n", encoding="utf-8")

    result = invoke(name)

    assert result.returncode == 1
    assert result.stdout == ""
    assert f"Could not resolve required {name}" in result.stderr
