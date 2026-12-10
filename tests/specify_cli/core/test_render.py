"""Tests for Harness-neutral Core Skill rendering."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from specify_cli._assets import _repo_root
from specify_cli.core.render import (
    render_handoffs,
    render_skill,
    render_skills,
    resolve_command_refs,
    rewrite_project_paths,
    split_frontmatter,
)

COMMANDS_DIR = _repo_root() / "templates" / "commands"
CORE_SKILLS = {
    "speckit-analyze",
    "speckit-checklist",
    "speckit-clarify",
    "speckit-constitution",
    "speckit-converge",
    "speckit-implement",
    "speckit-specify",
    "speckit-tasks",
}


def _write_template(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / f"{name}.md"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize("script_type", ["sh", "ps", "py"])
def test_renders_every_core_command_deterministically(script_type: str) -> None:
    first = render_skills(COMMANDS_DIR, script_type, version="9.9.9")
    second = render_skills(COMMANDS_DIR, script_type, version="9.9.9")

    assert [s.name for s in first] == sorted(CORE_SKILLS)
    assert first == second
    for skill in first:
        frontmatter, body = split_frontmatter(skill.content)
        assert frontmatter["name"] == skill.name
        assert frontmatter["description"]
        assert frontmatter["metadata"]["version"] == "9.9.9"
        assert "{SCRIPT}" not in body
        assert "{ARGS}" not in body
        assert "__SPECKIT_COMMAND_" not in skill.content
        assert "/speckit." not in body


def test_matches_skills_integration_output_modulo_invocation_prefix(tmp_path: Path) -> None:
    from specify_cli.integrations import INTEGRATION_REGISTRY
    from specify_cli.integrations.manifest import IntegrationManifest

    integration = INTEGRATION_REGISTRY["codex"]
    integration.setup(tmp_path, IntegrationManifest("codex", tmp_path), script_type="sh")

    def normalize(body: str) -> str:
        body = re.sub(r"\$(speckit-)", r"\1", body)
        lines = [line for line in body.splitlines() if "from hook command names" not in line]
        return "\n".join(lines).strip()

    for skill in render_skills(COMMANDS_DIR, "sh"):
        theirs = (tmp_path / ".agents" / "skills" / skill.name / "SKILL.md").read_text(
            encoding="utf-8"
        )
        their_meta, their_body = split_frontmatter(theirs)
        our_meta, our_body = split_frontmatter(skill.content)
        assert our_meta["name"] == their_meta["name"]
        assert our_meta["description"] == their_meta["description"]
        assert normalize(our_body.split("\n## Handoffs\n")[0]) == normalize(their_body)


def test_script_placeholder_uses_selected_variant(tmp_path: Path) -> None:
    template = _write_template(
        tmp_path,
        "demo",
        "---\ndescription: Demo\nscripts:\n  sh: scripts/bash/run.sh --json\n"
        "  ps: scripts/powershell/run.ps1 -Json\n  py: scripts/python/run.py --json\n---\n"
        "Run `{SCRIPT}` with {ARGS}.\n",
    )

    assert "Run `.specify/scripts/bash/run.sh --json` with $ARGUMENTS." in render_skill(
        template, "sh"
    ).content
    assert "`.specify/scripts/powershell/run.ps1 -Json`" in render_skill(template, "ps").content
    assert "`py3 .specify/scripts/python/run.py --json`" in render_skill(
        template, "py", python_interpreter="py3"
    ).content


def test_missing_script_variant_is_rejected(tmp_path: Path) -> None:
    template = _write_template(
        tmp_path, "demo", "---\ndescription: Demo\nscripts:\n  sh: scripts/bash/run.sh\n---\nBody\n"
    )

    with pytest.raises(ValueError, match="no 'ps' script variant"):
        render_skill(template, "ps")


def test_unknown_script_type_is_rejected(tmp_path: Path) -> None:
    template = _write_template(tmp_path, "demo", "---\ndescription: Demo\n---\nBody\n")

    with pytest.raises(ValueError, match="Unknown script type"):
        render_skill(template, "bat")


def test_handoffs_render_as_neutral_markdown() -> None:
    section = render_handoffs(
        {
            "handoffs": [
                {"label": "Build tasks", "agent": "speckit.tasks", "prompt": "Go", "send": True},
                {"label": "Clarify", "agent": "speckit.clarify"},
                {"label": "Ignored without agent"},
            ]
        }
    )

    assert section.startswith("## Handoffs\n")
    assert '- **Build tasks**: `speckit-tasks` with prompt "Go" (may run without further confirmation)' in section
    assert "- **Clarify**: `speckit-clarify`\n" in section
    assert "Ignored" not in section
    assert render_handoffs({}) == ""


def test_command_refs_and_paths_are_neutral() -> None:
    assert resolve_command_refs("run __SPECKIT_COMMAND_TASKS__ then __SPECKIT_COMMAND_GIT_COMMIT__") == (
        "run speckit-tasks then speckit-git-commit"
    )
    assert rewrite_project_paths("see scripts/bash/x.sh and ../../templates/t.md") == (
        "see .specify/scripts/bash/x.sh and .specify/templates/t.md"
    )
    assert rewrite_project_paths("keep .specify/memory/c.md") == "keep .specify/memory/c.md"


def test_frontmatter_is_valid_yaml_with_quoted_description(tmp_path: Path) -> None:
    template = _write_template(
        tmp_path, "demo", '---\ndescription: "Colon: and # hash"\n---\nBody\n'
    )

    meta, _ = split_frontmatter(render_skill(template, "sh").content)
    assert meta["description"] == "Colon: and # hash"
    assert yaml.safe_load(yaml.safe_dump(meta)) == meta
