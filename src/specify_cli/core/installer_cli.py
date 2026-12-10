"""``speckit-install``: write the global ``speckit-init`` Skill for a host.

This is the only host bootstrap step::

    uvx --from <source> speckit-install [--dest <dir>] [--source <spec>]

It writes ``<dest>/speckit-init/SKILL.md`` with the pinned engine source baked
in and never touches any project.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

import typer

from .._assets import _locate_core_pack, _repo_root
from .file_changes import atomic_write_bytes
from .source import SourceResolutionError, resolve_pinned_source

SKILL_NAME = "speckit-init"
PLACEHOLDER = "{{PINNED_SOURCE}}"


class InstallerError(Exception):
    """Expected failure while writing the global Skill."""


@dataclass(frozen=True)
class InstallerResult:
    path: Path
    source: str
    updated: bool


def default_skills_dir() -> Path:
    """Return the open Agent Skills user location, ``~/.agents/skills``."""
    return Path.home() / ".agents" / "skills"


def skill_template_path() -> Path:
    core_pack = _locate_core_pack()
    if core_pack is not None:
        candidate = core_pack / "skills" / SKILL_NAME / "SKILL.md"
        if candidate.is_file():
            return candidate
    return _repo_root() / "skills" / SKILL_NAME / "SKILL.md"


def render_init_skill(source: str, template: Path | None = None) -> str:
    path = template or skill_template_path()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InstallerError(f"speckit-init Skill source not found: {path}") from exc
    if PLACEHOLDER not in text:
        raise InstallerError(f"speckit-init Skill source has no {PLACEHOLDER} placeholder")
    return text.replace(PLACEHOLDER, source)


def install_init_skill(dest: Path, source: str) -> InstallerResult:
    """Write ``<dest>/speckit-init/SKILL.md`` for *source*."""
    content = render_init_skill(source).encode("utf-8")
    skill_dir = dest / SKILL_NAME
    target = skill_dir / "SKILL.md"
    for path in (dest, skill_dir, target):
        if path.is_symlink():
            raise InstallerError(f"Refusing to write through symlink: {path}")
    if target.exists() and not target.is_file():
        raise InstallerError(f"Not a regular file: {target}")
    try:
        skill_dir.mkdir(parents=True, exist_ok=True)
        updated = target.is_file()
        if updated and target.read_bytes() == content:
            return InstallerResult(target, source, updated=False)
        atomic_write_bytes(target, content, 0o644)
    except OSError as exc:
        raise InstallerError(f"Cannot write {target}: {exc}") from exc
    return InstallerResult(target, source, updated=updated)


app = typer.Typer(add_completion=False)


@app.command()
def speckit_install(
    dest: Path | None = typer.Option(
        None,
        "--dest",
        help="Global Skill directory (default: ~/.agents/skills).",
    ),
    source: str | None = typer.Option(
        None,
        "--source",
        help="Pinned engine source, e.g. git+https://github.com/<owner>/spec-kit@<commit>. "
        "Required when the install source cannot be resolved.",
    ),
) -> None:
    """Write the global speckit-init Skill. Never touches any project."""
    try:
        pinned = resolve_pinned_source(source)
        result = install_init_skill((dest or default_skills_dir()).expanduser(), pinned)
    except (SourceResolutionError, InstallerError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"speckit-init Skill written to {result.path}")
    typer.echo(f"Pinned engine: uvx --from {result.source} speckit")


def main() -> None:
    if os.name == "nt":
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
            except (AttributeError, ValueError, OSError):
                pass
    app()


if __name__ == "__main__":
    main()
