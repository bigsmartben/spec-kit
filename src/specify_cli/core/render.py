"""Deterministic, Harness-neutral rendering of Core command templates.

Each ``templates/commands/<name>.md`` renders to ``speckit-<name>/SKILL.md``
following the open Agent Skills layout. Rendering never depends on a
Harness: command references resolve to neutral Skill names, ``$ARGUMENTS``
stays the generic argument placeholder, and handoffs are rendered as plain
Markdown.
"""

from __future__ import annotations

import os
import re
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ..file_helper import FileHelper

SCRIPT_TYPES = ("sh", "ps", "py")
SKILL_COMPATIBILITY = "Requires spec-kit project structure with .specify/ directory"
SKILL_AUTHOR = "github-spec-kit"
ARG_PLACEHOLDER = "$ARGUMENTS"

_COMMAND_REF = re.compile(r"__SPECKIT_COMMAND_([A-Z][A-Z0-9_-]*)__")
_PROJECT_PATH = re.compile(
    r"""(?:(?<![.\w])(?P<parent>(?:\.\./){2,})|(?P<boundary>^|[\s`"'(\[{<=])(?P<rel>\.specify/|(?:\.?/))?)(?P<target>scripts|memory|templates)/"""
)
_SCRIPT_LINE = re.compile(r"^\s*([A-Za-z0-9_-]+):\s*(.+)$")


@dataclass(frozen=True)
class RenderedSkill:
    """A rendered Skill: its name and the full ``SKILL.md`` text."""

    name: str
    content: str


def default_script_type() -> str:
    """Return the platform default script variant."""
    return "ps" if os.name == "nt" else "sh"


def default_python_interpreter() -> str:
    """Return the interpreter used for the ``py`` script variant."""
    return "python" if os.name == "nt" else "python3"


def yaml_quote(value: Any) -> str:
    """Return *value* as a double-quoted YAML scalar on one line."""
    return yaml.safe_dump(
        str(value),
        default_style='"',
        allow_unicode=True,
        width=sys.maxsize,
    ).strip()


def skill_name(command: str) -> str:
    """Return the neutral Skill name for a command (``tasks`` → ``speckit-tasks``)."""
    return "speckit-" + command.replace(".", "-").replace("_", "-").lower()


def resolve_command_refs(content: str) -> str:
    """Replace ``__SPECKIT_COMMAND_<NAME>__`` with neutral Skill names."""
    return _COMMAND_REF.sub(
        lambda m: "speckit-" + m.group(1).lower().replace("_", "-"),
        content,
    )


def rewrite_project_paths(text: str) -> str:
    """Rewrite repository-relative asset paths to ``.specify/`` paths."""

    def _replace(m: re.Match[str]) -> str:
        target = m.group("target")
        if m.group("parent"):
            return f".specify/{target}/"
        if m.group("rel") == ".specify/":
            return m.group(0)
        return f"{m.group('boundary')}.specify/{target}/"

    return _PROJECT_PATH.sub(_replace, text)


def split_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    """Return ``(frontmatter, body)``; the body keeps text after the closing ``---``."""
    if not raw.startswith("---"):
        return {}, raw
    lines = raw.splitlines(keepends=True)
    close = next(
        (i for i in range(1, len(lines)) if lines[i].rstrip() == "---"),
        None,
    )
    if close is None:
        return {}, raw
    try:
        data = yaml.safe_load("".join(lines[1:close]))
    except yaml.YAMLError:
        data = None
    body = lines[close][3:] + "".join(lines[close + 1 :])
    return (data if isinstance(data, dict) else {}), body


def _script_commands(frontmatter: dict[str, Any]) -> dict[str, str]:
    scripts = frontmatter.get("scripts")
    if not isinstance(scripts, dict):
        return {}
    return {
        str(key): str(value).strip()
        for key, value in scripts.items()
        if isinstance(value, str) and value.strip()
    }


def _script_invocation(
    frontmatter: dict[str, Any], script_type: str, python_interpreter: str
) -> str:
    commands = _script_commands(frontmatter)
    if not commands:
        return ""
    command = commands.get(script_type)
    if command is None:
        available = ", ".join(sorted(commands)) or "none"
        raise ValueError(
            f"Template has no {script_type!r} script variant (available: {available})"
        )
    if script_type == "py":
        command = f"{python_interpreter} {command}"
    return command


def _handoffs(frontmatter: dict[str, Any]) -> list[dict[str, Any]]:
    raw = frontmatter.get("handoffs")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and item.get("agent")]


def render_handoffs(frontmatter: dict[str, Any]) -> str:
    """Render template handoffs as a neutral Markdown section, or ``""``."""
    items = _handoffs(frontmatter)
    if not items:
        return ""
    lines = [
        "## Handoffs",
        "",
        "When this Skill completes, offer these follow-up Skills:",
        "",
    ]
    for item in items:
        target = skill_name(str(item["agent"]).removeprefix("speckit."))
        label = str(item.get("label") or target).strip()
        line = f"- **{label}**: `{target}`"
        prompt = str(item.get("prompt") or "").strip()
        if prompt:
            line += f" with prompt \"{prompt}\""
        if item.get("send") is True:
            line += " (may run without further confirmation)"
        lines.append(line)
    return "\n".join(lines) + "\n"


def render_body(
    body: str,
    script_command: str = "",
) -> str:
    """Apply the neutral body transformations."""
    if script_command:
        body = body.replace("{SCRIPT}", script_command)
    body = body.replace("{ARGS}", ARG_PLACEHOLDER)
    body = rewrite_project_paths(body)
    return resolve_command_refs(body)


def render_frontmatter(
    name: str, description: str, source: str, version: str | None
) -> str:
    lines = [
        f"name: {yaml_quote(name)}",
        f"description: {yaml_quote(description)}",
        f"compatibility: {yaml_quote(SKILL_COMPATIBILITY)}",
        "metadata:",
        f"  author: {yaml_quote(SKILL_AUTHOR)}",
        f"  source: {yaml_quote(source)}",
    ]
    if version:
        lines.append(f"  version: {yaml_quote(version)}")
    return "\n".join(lines)


def render_skill(
    template: Path,
    script_type: str,
    *,
    version: str | None = None,
    python_interpreter: str | None = None,
) -> RenderedSkill:
    """Render one command template into a neutral Skill."""
    with FileHelper(template.parent) as files:
        return _render_skill(files, template.name, script_type, version, python_interpreter)


def read_template_text(files: FileHelper, path: Path | str) -> str:
    """Read a UTF-8 template and normalize source line endings."""
    return files.read_text(path).replace("\r\n", "\n").replace("\r", "\n")


def _render_skill(
    files: FileHelper, filename: str, script_type: str,
    version: str | None, python_interpreter: str | None,
) -> RenderedSkill:
    if script_type not in SCRIPT_TYPES:
        raise ValueError(
            f"Unknown script type {script_type!r}; expected one of {', '.join(SCRIPT_TYPES)}"
        )
    raw = read_template_text(files, filename)
    frontmatter, body = split_frontmatter(raw)
    command = Path(filename).stem
    name = skill_name(command)
    script_command = _script_invocation(
        frontmatter,
        script_type,
        python_interpreter or default_python_interpreter(),
    )
    rendered_body = render_body(body, script_command)
    handoffs = render_handoffs(frontmatter)
    if handoffs:
        rendered_body = rendered_body.rstrip("\n") + "\n\n" + handoffs
    description = str(frontmatter.get("description") or "").strip()
    if not description:
        description = f"Spec Kit: {command} workflow"
    header = render_frontmatter(
        name, description, f"templates/commands/{filename}", version
    )
    return RenderedSkill(name=name, content=f"---\n{header}\n---\n{rendered_body}")


def render_skills(
    commands_dir: Path,
    script_type: str,
    *,
    version: str | None = None,
    python_interpreter: str | None = None,
) -> list[RenderedSkill]:
    """Render every ``*.md`` command template in *commands_dir*, sorted by name."""
    with FileHelper(commands_dir) as files:
        return [
            _render_skill(files, path.name, script_type, version, python_interpreter)
            for path in files.iterdir(".", select=lambda name: Path(name).match("*.md"))
            if stat.S_ISREG(files.stat(path).st_mode)
        ]
