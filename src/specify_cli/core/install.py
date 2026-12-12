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
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .._assets import _locate_core_pack, _repo_root, get_speckit_version
from ..file_helper import FileHelper, FileHelperError
from .manifest import CoreManifest
from .render import (
    SCRIPT_TYPES, default_python_interpreter, read_template_text, render_skills,
    resolve_command_refs,
)
from .source import engine_command, validate_source

CORE_STATE_FILE = ".specify/core.json"
CORE_STATE_SCHEMA = 1
LOCK_FILE = ".specify/core.lock"
SPECIFY_GITIGNORE = """\
# Machine-local Spec Kit state - not meant to be shared.
# Managed by Spec Kit Core; safe to edit (your changes are preserved on refresh).

# Local pointer to the current feature directory.
feature.json

# Core install lock.
core.lock
"""
_SKIPPED_TEMPLATES = frozenset({"vscode-settings.json"})


class CoreInstallError(Exception):
    """Expected failure of a Core installation operation."""


@dataclass(frozen=True)
class CoreAssets:
    """Locations of the packaged Core assets."""

    commands: Path
    templates: Path
    scripts: Path
    workflows: Path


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
    core_pack = _locate_core_pack()
    if core_pack is not None:
        return CoreAssets(
            commands=core_pack / "commands",
            templates=core_pack / "templates",
            scripts=core_pack / "scripts",
            workflows=core_pack / "workflows",
        )
    root = _repo_root()
    return CoreAssets(
        commands=root / "templates" / "commands",
        templates=root / "templates",
        scripts=root / "scripts",
        workflows=root / "workflows",
    )


def script_variant_dirs(script_type: str) -> tuple[str, ...]:
    """Return the ``scripts/`` variant directories installed for *script_type*."""
    if script_type == "py":
        return ("python", "powershell" if os.name == "nt" else "bash")
    return ("bash" if script_type == "sh" else "powershell",)


def _script_mode(src: Path, content: bytes, mode: int) -> int:
    mode &= 0o777
    if os.name != "nt" and src.suffix == ".sh" and content.startswith(b"#!") and not mode & 0o111:
        mode |= ((mode & 0o444) >> 2) | 0o100
    return mode


def _iter_files(files: FileHelper, directory: Path) -> Iterator[tuple[Path, int]]:
    for path in files.iterdir(directory, select=lambda name: name != "__pycache__"):
        mode = files.stat(path).st_mode
        if stat.S_ISDIR(mode):
            yield from _iter_files(files, path)
        else:
            yield path, mode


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

    try:
        with FileHelper(assets.templates) as templates:
            for src in templates.iterdir(
                ".", select=lambda name: name not in _SKIPPED_TEMPLATES and not name.startswith("."),
            ):
                if not stat.S_ISREG(templates.stat(src).st_mode):
                    continue
                text = resolve_command_refs(read_template_text(templates, src))
                planned.append(PlannedFile(f".specify/templates/{src.name}", text.encode("utf-8")))

        with FileHelper(assets.scripts) as scripts:
            for variant in script_variant_dirs(script_type):
                for src, mode in sorted(_iter_files(scripts, Path(variant))):
                    rel = src.relative_to(scripts.root).as_posix()
                    data = scripts.read_bytes(src)
                    planned.append(PlannedFile(f".specify/scripts/{rel}", data, _script_mode(src, data, mode)))

        with FileHelper(assets.workflows) as workflows:
            workflow = "speckit/workflow.yml"
            planned.append(PlannedFile(f".specify/workflows/{workflow}", workflows.read_bytes(workflow)))

        skills = render_skills(
            assets.commands,
            script_type,
            version=version,
            python_interpreter=python_interpreter or default_python_interpreter(),
        )
    except (OSError, ValueError) as exc:
        raise CoreInstallError(str(exc)) from exc
    for skill in skills:
        planned.append(
            PlannedFile(f".specify/skills/{skill.name}/SKILL.md", skill.content.encode("utf-8"))
        )

    planned.append(PlannedFile(".specify/.gitignore", SPECIFY_GITIGNORE.encode("utf-8")))
    return planned


@contextmanager
def _project_files(project_root: Path) -> Iterator[FileHelper]:
    try:
        files = FileHelper(project_root)
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise CoreInstallError(f"Project directory does not exist: {project_root}") from exc
    except (OSError, ValueError) as exc:
        raise CoreInstallError(f"Cannot open project directory {project_root}: {exc}") from exc
    with files:
        yield files


def _load_manifest(files: FileHelper) -> CoreManifest | None:
    try:
        files.stat(".specify/core.manifest.json")
        return CoreManifest.load_project(files.canonical_root)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise CoreInstallError(f"Cannot read Core manifest: {exc}") from exc


def read_core_state(project_root: Path) -> dict[str, Any] | None:
    """Return ``.specify/core.json`` as a dict, or None when absent."""
    try:
        with FileHelper(project_root) as files:
            data = json.loads(files.read_text(CORE_STATE_FILE))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, FileHelperError) as exc:
        raise CoreInstallError(f"Cannot read {CORE_STATE_FILE}: {exc}") from exc
    if not isinstance(data, dict):
        raise CoreInstallError(f"{CORE_STATE_FILE} must contain a JSON object")
    return data


def _write_core_state(files: FileHelper, data: dict[str, Any]) -> None:
    content = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
    files.write_bytes(CORE_STATE_FILE, content, respect_umask=True)


def _current_hash(files: FileHelper, path: Path) -> str:
    with files.open_read(path) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _prune_empty_parents(files: FileHelper, directory: Path, stop: Path) -> None:
    while directory != stop and stop in directory.parents:
        try:
            files.delete(directory, directory=True)
        except (OSError, FileHelperError):
            return
        directory = directory.parent


def _ensure_constitution(files: FileHelper) -> bool:
    memory = Path(".specify/memory/constitution.md")
    template = Path(".specify/templates/constitution-template.md")
    try:
        files.stat(memory)
    except FileNotFoundError:
        pass
    except FileHelperError:
        return False
    else:
        return False
    try:
        if not stat.S_ISREG(files.stat(template).st_mode):
            return False
        content = files.read_bytes(template)
    except (FileNotFoundError, FileHelperError):
        return False
    files.mkdir(memory.parent, exist_ok=True)
    try:
        files.create_bytes(memory, content)
    except FileExistsError:
        return False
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
    try:
        pinned = validate_source(source)
    except ValueError as exc:
        raise CoreInstallError(str(exc)) from exc
    version = get_speckit_version()
    planned = plan_core_files(
        script_type, assets=assets, version=version, python_interpreter=python_interpreter
    )

    try:
        with _project_files(project_root) as files:
            root = files.canonical_root
            result = CoreInstallResult(root, pinned, version, script_type)
            files.mkdir(".specify", exist_ok=True)
            with files.exclusive_lock(LOCK_FILE):
                _install_files(files, planned, result, force=force)
    except (OSError, ValueError) as exc:
        raise CoreInstallError(str(exc)) from exc
    return result


def _install_files(
    files: FileHelper, planned: list[PlannedFile], result: CoreInstallResult, *, force: bool,
) -> None:
    root = files.canonical_root
    previous = _load_manifest(files)
    prior = previous.files if previous is not None else {}
    manifest = previous if previous is not None else CoreManifest.for_project(root)
    manifest.version = result.version

    for item in planned:
        path = Path(item.rel)
        digest = hashlib.sha256(item.content).hexdigest()
        try:
            mode = files.stat(path).st_mode
        except FileNotFoundError:
            mode = None
        except (FileHelperError, NotADirectoryError):
            result.skipped.append(item.rel)
            continue
        if mode is not None:
            if not stat.S_ISREG(mode):
                result.skipped.append(item.rel)
                continue
            try:
                current = _current_hash(files, path)
            except OSError:
                current = None
            except FileHelperError:
                result.skipped.append(item.rel)
                continue
            if current == digest:
                manifest.record_installed_file(item.rel, digest, written=False)
                result.unchanged.append(item.rel)
                continue
            tracked = item.rel in prior and not manifest.is_recovered(item.rel)
            if not force and not (tracked and current == prior[item.rel]):
                (result.preserved if item.rel in prior else result.skipped).append(item.rel)
                continue
        try:
            files.mkdir(path.parent, parents=True, exist_ok=True)
            if item.mode is not None:
                files.write_bytes(path, item.content, mode=item.mode, respect_umask=True)
            elif mode is None:
                files.write_bytes(path, item.content, mode=0o666, respect_umask=True)
            else:
                files.write_bytes(path, item.content, mode=mode & 0o777)
        except (FileHelperError, IsADirectoryError, NotADirectoryError):
            result.skipped.append(item.rel)
            continue
        manifest.record_installed_file(item.rel, digest, written=True)
        result.written.append(item.rel)

    for rel in sorted(prior.keys() - {item.rel for item in planned}):
        path = Path(rel)
        if path.anchor or ".." in path.parts:
            continue
        try:
            if not stat.S_ISREG(files.stat(path).st_mode):
                result.stale_preserved.append(rel)
            elif not force and _current_hash(files, path) != prior[rel]:
                result.stale_preserved.append(rel)
            else:
                files.delete(path, directory=False)
                result.removed.append(rel)
                _prune_empty_parents(files, path.parent, Path(".specify"))
        except FileNotFoundError:
            pass
        except (OSError, FileHelperError):
            result.stale_preserved.append(rel)
        manifest.remove(rel)

    manifest.save()
    result.constitution_created = _ensure_constitution(files)
    _write_core_state(
        files,
        {
            "schema_version": CORE_STATE_SCHEMA,
            "source": result.source,
            "engine": engine_command(result.source),
            "version": result.version,
            "script": result.script_type,
            "installed_at": datetime.now(timezone.utc).isoformat(),
        },
    )


def core_status(project_root: Path) -> CoreStatus:
    """Report Core installation state for *project_root*."""
    with _project_files(project_root) as files:
        root = files.canonical_root
        state = read_core_state(root)
        manifest = _load_manifest(files)
        status = CoreStatus(root, installed=state is not None and manifest is not None)
        if state is not None:
            status.source = _str_or_none(state.get("source"))
            status.version = _str_or_none(state.get("version"))
            status.script_type = _str_or_none(state.get("script"))
        if manifest is not None:
            tracked = manifest.files
            status.tracked = len(tracked)
            for rel, expected in sorted(tracked.items()):
                path = Path(rel)
                if path.anchor or ".." in path.parts:
                    continue
                try:
                    if _current_hash(files, path) != expected:
                        status.modified.append(rel)
                except FileNotFoundError:
                    status.missing.append(rel)
                except (OSError, FileHelperError):
                    status.modified.append(rel)
    return status


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def core_uninstall(project_root: Path, *, force: bool = False) -> CoreUninstallResult:
    """Remove Core-managed files, keeping user-modified files unless *force*."""
    try:
        with _project_files(project_root) as files:
            root = files.canonical_root
            result = CoreUninstallResult(root)
            files.mkdir(".specify", exist_ok=True)
            with files.exclusive_lock(LOCK_FILE):
                manifest = _load_manifest(files)
                if manifest is None:
                    raise CoreInstallError("Core is not installed in this project.")
                removed, skipped = manifest.uninstall(
                    root, force=force, stop_dirs=(root / ".specify",)
                )
                result.removed = sorted(p.relative_to(root).as_posix() for p in removed)
                result.preserved = sorted(p.relative_to(root).as_posix() for p in skipped)
                try:
                    files.delete(CORE_STATE_FILE, directory=False)
                except FileNotFoundError:
                    pass
                except (FileHelperError, IsADirectoryError):
                    result.preserved.append(CORE_STATE_FILE)
                else:
                    result.removed.append(CORE_STATE_FILE)
    except (OSError, ValueError) as exc:
        raise CoreInstallError(str(exc)) from exc
    return result
