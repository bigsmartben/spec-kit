"""Frozen Core invariants for the Core Workflow-only restructuring.

See ``design/core-workflow-only.md`` (Freeze Boundary). These assertions must
hold before, during, and after every migration phase.
"""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
COMMANDS_DIR = REPO_ROOT / "templates" / "commands"
WORKFLOW_FILE = REPO_ROOT / "workflows" / "speckit" / "workflow.yml"

CORE_COMMANDS = (
    "analyze",
    "checklist",
    "clarify",
    "constitution",
    "converge",
    "implement",
    "specify",
    "tasks",
)

EXPECTED_SCRIPTS = {
    "analyze": "check-prerequisites --json --require-contract --require-tasks --include-tasks",
    "checklist": "check-prerequisites --json --template checklist-template",
    "clarify": "check-prerequisites --json --require-contract",
    "constitution": "resolve-template constitution-template --json",
    "converge": "check-prerequisites --json --require-contract --require-tasks --include-tasks",
    "implement": "check-prerequisites --json --require-contract --require-tasks --include-tasks",
    "specify": "resolve-template spec-template --json",
    "tasks": "setup-tasks --json",
}

EXPECTED_HANDOFFS = {
    "analyze": [],
    "checklist": [],
    "clarify": ["speckit.tasks"],
    "constitution": ["speckit.specify"],
    "converge": [],
    "implement": [],
    "specify": ["speckit.tasks", "speckit.clarify"],
    "tasks": ["speckit.analyze", "speckit.implement"],
}

ARTIFACT_TEMPLATES = (
    "checklist-template.md",
    "constitution-template.md",
    "prototype-template.md",
    "quickstart-template.md",
    "spec-template.md",
    "tasks-template.md",
)


def _frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---"), path
    end = text.index("\n---", 3)
    return yaml.safe_load(text[3:end]) or {}


def _normalize_script(cmd: str) -> str:
    """Reduce a script invocation to a variant-neutral form."""
    tokens = cmd.split()
    script = Path(tokens[0]).stem.replace("_", "-")
    args = []
    for tok in tokens[1:]:
        if tok.startswith("-") and not tok.startswith("--"):
            # PowerShell -RequireContract -> --require-contract
            name = tok[1:]
            kebab = "".join("-" + c.lower() if c.isupper() else c for c in name)
            tok = "-" + kebab
        args.append(tok)
    return " ".join([script, *args])


def test_core_command_set_is_complete() -> None:
    names = sorted(p.stem for p in COMMANDS_DIR.glob("*.md"))
    assert names == sorted(CORE_COMMANDS)


def test_core_commands_keep_all_script_variants() -> None:
    for name in CORE_COMMANDS:
        scripts = _frontmatter(COMMANDS_DIR / f"{name}.md").get("scripts")
        assert set(scripts) == {"sh", "ps", "py"}, name
        assert scripts["sh"].startswith("scripts/bash/"), name
        assert scripts["ps"].startswith("scripts/powershell/"), name
        assert scripts["py"].startswith("scripts/python/"), name
        for variant, cmd in scripts.items():
            assert _normalize_script(cmd) == EXPECTED_SCRIPTS[name], (name, variant)
            assert (REPO_ROOT / cmd.split()[0]).is_file(), (name, variant)


def test_core_command_handoffs_are_frozen() -> None:
    for name in CORE_COMMANDS:
        handoffs = _frontmatter(COMMANDS_DIR / f"{name}.md").get("handoffs") or []
        assert [h["agent"] for h in handoffs] == EXPECTED_HANDOFFS[name], name
        for handoff in handoffs:
            assert handoff.get("label"), name
            assert handoff.get("prompt"), name


def test_speckit_workflow_shape_is_frozen() -> None:
    data = yaml.safe_load(WORKFLOW_FILE.read_text(encoding="utf-8"))
    assert data["workflow"]["id"] == "speckit"
    steps = data["steps"]
    assert [s["id"] for s in steps] == ["specify", "review-spec", "tasks", "implement"]
    assert [s.get("command") for s in steps] == [
        "speckit.specify",
        None,
        "speckit.tasks",
        "speckit.implement",
    ]
    for step in steps:
        if step.get("command"):
            assert step["input"] == {"args": "{{ inputs.spec }}"}, step["id"]
    gate = steps[1]
    assert gate["type"] == "gate"
    assert gate["verdict_input"] == "speckit_review_spec_verdict"
    assert gate["message"] == (
        "Review the generated specification and UAT contract before task generation."
    )
    assert gate["options"] == ["approve", "reject"]
    assert gate["on_reject"] == "abort"
    inputs = data["inputs"]
    assert inputs["spec"]["required"] is True
    assert inputs["speckit_review_spec_verdict"]["default"] == ""


def test_speckit_workflow_is_integration_neutral() -> None:
    data = yaml.safe_load(WORKFLOW_FILE.read_text(encoding="utf-8"))
    assert "integrations" not in (data.get("requires") or {})
    assert "integration" not in data["inputs"]
    for step in data["steps"]:
        assert "integration" not in step, step["id"]


def test_core_commands_have_no_hook_preset_or_extension_coupling() -> None:
    forbidden = (
        "extensions.yml",
        "hooks.before_",
        "hooks.after_",
        "Extension Hooks",
        "extension hook",
        ".specify/presets",
        ".specify/extensions",
        "Pre-Execution Checks",
        "Post-Execution Checks",
    )
    for name in CORE_COMMANDS:
        text = (COMMANDS_DIR / f"{name}.md").read_text(encoding="utf-8")
        lowered = text.lower()
        for token in forbidden:
            assert token.lower() not in lowered, (name, token)


def test_core_artifact_templates_exist() -> None:
    for name in ARTIFACT_TEMPLATES:
        assert (REPO_ROOT / "templates" / name).is_file(), name


def test_core_scripts_exist_for_every_variant() -> None:
    expected = {
        "bash": ["common.sh", "check-prerequisites.sh", "resolve-template.sh", "setup-tasks.sh"],
        "powershell": [
            "common.ps1",
            "check-prerequisites.ps1",
            "resolve-template.ps1",
            "setup-tasks.ps1",
        ],
        "python": ["common.py", "check_prerequisites.py", "resolve_template.py", "setup_tasks.py"],
    }
    for variant, files in expected.items():
        for name in files:
            assert (REPO_ROOT / "scripts" / variant / name).is_file(), (variant, name)
