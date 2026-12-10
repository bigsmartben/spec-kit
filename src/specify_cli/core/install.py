"""Core installation operations: ``core install``, ``core status``, ``core uninstall``.

Core materializes ``.specify/`` (templates, scripts, the ``speckit`` workflow,
memory) and the rendered Harness-neutral Skill set under ``.specify/skills/``.
Every managed file is hash-tracked in ``.specify/core.manifest.json`` so a
re-install refreshes unmodified files, preserves user edits, and removes
files a newer Core no longer ships. The pinned engine source is recorded in
``.specify/core.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .._assets import _locate_core_pack, _repo_root, get_speckit_version
from .file_changes import atomic_write_bytes
from .locks import ensure_safe_directory, exclusive_project_lock
from .manifest import CoreManifest, _sha256, _validate_record_path
from .render import SCRIPT_TYPES, default_python_interpreter, render_skills, resolve_command_refs
from .source import engine_command, validate_source

CORE_STATE_FILE = ".specify/core.json"
CORE_STATE_SCHEMA = 1
LOCK_NAME = "core.lock"
SPECIFY_GITIGNORE = """\
# Machine-local Spec Kit state - not meant to be shared.
# Managed by Spec Kit Core; safe to edit (your changes are preserved on refresh).

# Local pointer to the current feature directory.
feature.json

# Core install lock.
core.lock
"""
_SKIPPED_TEMPLATES = frozenset({"vscode-settings.json"})
_COMMON_SCRIPTS = frozenset({"common.sh", "common.ps1", "common.py"})


class CoreInstallError(Exception):
    """Expected failure of a Core installation operation."""


@dataclass(frozen=True)
class CoreAssets:
    """Locations of the packaged Core assets."""

    commands: Path
    templates: Path
    scripts: Path
    workflows: Path
    section_engine: Path


@dataclass(frozen=True)
class PlannedFile:
    rel: str
    content: bytes
    mode: int | None = None


@dataclass
class CoreInstallResult:
    project_root: Path
    source: str
    version: str
    script_type: str
    written: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    preserved: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    stale_preserved: list[str] = field(default_factory=list)
    constitution_created: bool = False


@dataclass
class CoreStatus:
    project_root: Path
    installed: bool
    source: str | None = None
    version: str | None = None
    script_type: str | None = None
    tracked: int = 0
    modified: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


@dataclass
class CoreUninstallResult:
    project_root: Path
    removed: list[str] = field(default_factory=list)
    preserved: list[str] = field(default_factory=list)


def locate_core_assets() -> CoreAssets:
    """Return the packaged Core asset locations (wheel ``core_pack`` or checkout)."""
    section_engine = Path(__file__).resolve().parent.parent / "markdown_sections.py"
    core_pack = _locate_core_pack()
    if core_pack is not None:
        return CoreAssets(
            commands=core_pack / "commands",
            templates=core_pack / "templates",
            scripts=core_pack / "scripts",
            workflows=core_pack / "workflows",
            section_engine=section_engine,
        )
    root = _repo_root()
    return CoreAssets(
        commands=root / "templates" / "commands",
        templates=root / "templates",
        scripts=root / "scripts",
        workflows=root / "workflows",
        section_engine=section_engine,
    )


def script_variant_dirs(script_type: str) -> tuple[str, ...]:
    """Return the ``scripts/`` variant directories installed for *script_type*."""
    if script_type == "py":
        return ("python", "powershell" if os.name == "nt" else "bash")
    return ("bash" if script_type == "sh" else "powershell",)


def _script_mode(src: Path, content: bytes) -> int:
    mode = src.stat().st_mode & 0o777
    if os.name != "nt" and src.suffix == ".sh" and content.startswith(b"#!") and not mode & 0o111:
        mode |= ((mode & 0o444) >> 2) | 0o100
    return mode


def _iter_files(directory: Path) -> Iterator[Path]:
    for path in sorted(directory.rglob("*")):
        if path.is_file() and not path.is_symlink() and "__pycache__" not in path.parts:
            yield path


def plan_core_files(
    script_type: str,
    *,
    assets: CoreAssets | None = None,
    version: str | None = None,
    python_interpreter: str | None = None,
) -> list[PlannedFile]:
    """Return every Core-managed file for *script_type*, in a stable order."""
    if script_type not in SCRIPT_TYPES:
        raise CoreInstallError(
            f"Unknown script type {script_type!r}; expected one of {', '.join(SCRIPT_TYPES)}."
        )
    assets = assets or locate_core_assets()
    planned: list[PlannedFile] = []

    if not assets.templates.is_dir():
        raise CoreInstallError(f"Core templates not found: {assets.templates}")
    for src in sorted(assets.templates.iterdir()):
        if not src.is_file() or src.name in _SKIPPED_TEMPLATES or src.name.startswith("."):
            continue
        text = resolve_command_refs(src.read_text(encoding="utf-8"))
        planned.append(PlannedFile(f".specify/templates/{src.name}", text.encode("utf-8")))

    for variant in script_variant_dirs(script_type):
        variant_src = assets.scripts / variant
        if not variant_src.is_dir():
            raise CoreInstallError(f"Core scripts not found: {variant_src}")
        sources = list(_iter_files(variant_src))
        rels = {src.relative_to(variant_src).as_posix(): src for src in sources}
        if any(src.name in _COMMON_SCRIPTS for src in sources):
            rels.setdefault(assets.section_engine.name, assets.section_engine)
        for rel, src in sorted(rels.items()):
            data = src.read_bytes()
            planned.append(
                PlannedFile(f".specify/scripts/{variant}/{rel}", data, _script_mode(src, data))
            )

    workflow = assets.workflows / "speckit" / "workflow.yml"
    if not workflow.is_file():
        raise CoreInstallError(f"Core workflow not found: {workflow}")
    planned.append(PlannedFile(".specify/workflows/speckit/workflow.yml", workflow.read_bytes()))

    if not assets.commands.is_dir():
        raise CoreInstallError(f"Core command templates not found: {assets.commands}")
    try:
        skills = render_skills(
            assets.commands,
            script_type,
            version=version,
            python_interpreter=python_interpreter or default_python_interpreter(),
        )
    except ValueError as exc:
        raise CoreInstallError(str(exc)) from exc
    for skill in skills:
        planned.append(
            PlannedFile(f".specify/skills/{skill.name}/SKILL.md", skill.content.encode("utf-8"))
        )

    planned.append(PlannedFile(".specify/.gitignore", SPECIFY_GITIGNORE.encode("utf-8")))
    return planned


def _require_project_dir(project_root: Path) -> Path:
    if not project_root.is_dir():
        raise CoreInstallError(f"Project directory does not exist: {project_root}")
    return project_root.resolve()


def _load_manifest(project_root: Path) -> CoreManifest | None:
    try:
        return CoreManifest.load_project(project_root)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise CoreInstallError(f"Cannot read Core manifest: {exc}") from exc


def read_core_state(project_root: Path) -> dict[str, Any] | None:
    """Return ``.specify/core.json`` as a dict, or None when absent."""
    path = project_root / CORE_STATE_FILE
    if path.is_symlink():
        raise CoreInstallError(f"Refusing to read symlinked {CORE_STATE_FILE}")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise CoreInstallError(f"Cannot read {CORE_STATE_FILE}: {exc}") from exc
    if not isinstance(data, dict):
        raise CoreInstallError(f"{CORE_STATE_FILE} must contain a JSON object")
    return data


def _write_core_state(project_root: Path, data: dict[str, Any]) -> None:
    path = project_root / CORE_STATE_FILE
    ensure_safe_directory(project_root, path.parent)
    if path.is_symlink():
        raise CoreInstallError(f"Refusing to overwrite symlinked {CORE_STATE_FILE}")
    content = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
    atomic_write_bytes(path, content, 0o644)


def _current_hash(path: Path) -> str | None:
    try:
        return _sha256(path)
    except OSError:
        return None


def _prune_empty_parents(directory: Path, stop: Path) -> None:
    while directory != stop and stop in directory.parents:
        if directory.is_symlink():
            return
        try:
            directory.rmdir()
        except OSError:
            return
        directory = directory.parent


def _ensure_constitution(project_root: Path) -> bool:
    memory = project_root / ".specify" / "memory" / "constitution.md"
    template = project_root / ".specify" / "templates" / "constitution-template.md"
    if memory.exists() or memory.is_symlink() or not template.is_file() or template.is_symlink():
        return False
    ensure_safe_directory(project_root, memory.parent)
    atomic_write_bytes(memory, template.read_bytes(), 0o644)
    return True


def core_install(
    project_root: Path,
    *,
    source: str,
    script_type: str,
    force: bool = False,
    assets: CoreAssets | None = None,
    python_interpreter: str | None = None,
) -> CoreInstallResult:
    """Install or refresh Core in *project_root*."""
    root = _require_project_dir(project_root)
    try:
        pinned = validate_source(source)
    except ValueError as exc:
        raise CoreInstallError(str(exc)) from exc
    version = get_speckit_version()
    planned = plan_core_files(
        script_type, assets=assets, version=version, python_interpreter=python_interpreter
    )
    result = CoreInstallResult(root, pinned, version, script_type)

    try:
        with exclusive_project_lock(root, LOCK_NAME):
            previous = _load_manifest(root)
            prior = previous.files if previous is not None else {}
            manifest = previous if previous is not None else CoreManifest.for_project(root)
            manifest.version = version
            seen: set[str] = set()

            for item in planned:
                seen.add(item.rel)
                dst = root / item.rel
                try:
                    _validate_record_path(Path(item.rel), root)
                except ValueError:
                    result.skipped.append(item.rel)
                    continue
                if dst.exists() and not dst.is_file():
                    result.skipped.append(item.rel)
                    continue
                if dst.is_file():
                    current = _current_hash(dst)
                    new_hash = hashlib.sha256(item.content).hexdigest()
                    if current == new_hash:
                        manifest.record_existing(item.rel)
                        result.unchanged.append(item.rel)
                        continue
                    tracked = item.rel in prior and not manifest.is_recovered(item.rel)
                    if not force and not (tracked and current == prior[item.rel]):
                        if item.rel in prior:
                            result.preserved.append(item.rel)
                        else:
                            result.skipped.append(item.rel)
                        continue
                try:
                    ensure_safe_directory(root, dst.parent)
                    manifest.record_file(item.rel, item.content, mode=item.mode)
                except ValueError:
                    result.skipped.append(item.rel)
                    continue
                result.written.append(item.rel)

            for rel, recorded in sorted(prior.items()):
                if rel in seen:
                    continue
                rel_path = Path(rel)
                if rel_path.is_absolute() or ".." in rel_path.parts:
                    manifest.remove(rel)
                    continue
                dst = root / rel_path
                if not dst.exists() and not dst.is_symlink():
                    manifest.remove(rel)
                    continue
                if dst.is_symlink() or not dst.is_file():
                    result.stale_preserved.append(rel)
                    manifest.remove(rel)
                    continue
                if _current_hash(dst) != recorded and not force:
                    result.stale_preserved.append(rel)
                    manifest.remove(rel)
                    continue
                try:
                    _validate_record_path(rel_path, root)
                    dst.unlink()
                except (OSError, ValueError):
                    result.stale_preserved.append(rel)
                else:
                    result.removed.append(rel)
                    _prune_empty_parents(dst.parent, root / ".specify")
                manifest.remove(rel)

            manifest.save()
            result.constitution_created = _ensure_constitution(root)
            _write_core_state(
                root,
                {
                    "schema_version": CORE_STATE_SCHEMA,
                    "source": pinned,
                    "engine": engine_command(pinned),
                    "version": version,
                    "script": script_type,
                    "installed_at": datetime.now(timezone.utc).isoformat(),
                },
            )
    except (OSError, ValueError) as exc:
        raise CoreInstallError(str(exc)) from exc
    return result


def core_status(project_root: Path) -> CoreStatus:
    """Report Core installation state for *project_root*."""
    root = _require_project_dir(project_root)
    state = read_core_state(root)
    manifest = _load_manifest(root)
    status = CoreStatus(root, installed=state is not None and manifest is not None)
    if state is not None:
        status.source = _str_or_none(state.get("source"))
        status.version = _str_or_none(state.get("version"))
        status.script_type = _str_or_none(state.get("script"))
    if manifest is not None:
        files = manifest.files
        status.tracked = len(files)
        status.modified = sorted(manifest.check_modified())
        status.missing = sorted(
            rel
            for rel in files
            if not (root / rel).exists() and not (root / rel).is_symlink()
        )
    return status


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def core_uninstall(project_root: Path, *, force: bool = False) -> CoreUninstallResult:
    """Remove Core-managed files, keeping user-modified files unless *force*."""
    root = _require_project_dir(project_root)
    result = CoreUninstallResult(root)
    try:
        with exclusive_project_lock(root, LOCK_NAME):
            manifest = _load_manifest(root)
            if manifest is None:
                raise CoreInstallError("Core is not installed in this project.")
            removed, skipped = manifest.uninstall(
                root, force=force, stop_dirs=(root / ".specify",)
            )
            result.removed = sorted(p.relative_to(root).as_posix() for p in removed)
            result.preserved = sorted(p.relative_to(root).as_posix() for p in skipped)
            state = root / CORE_STATE_FILE
            if state.is_file() and not state.is_symlink():
                state.unlink()
                result.removed.append(CORE_STATE_FILE)
    except (OSError, ValueError) as exc:
        raise CoreInstallError(str(exc)) from exc
    lock = root / ".specify" / LOCK_NAME
    try:
        if lock.is_file() and not lock.is_symlink():
            lock.unlink()
    except OSError:
        pass
    return result
