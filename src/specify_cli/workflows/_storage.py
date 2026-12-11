"""Transport-neutral validation of existing workflow storage boundaries."""

import re
from pathlib import Path

from ..file_helper import FileHelper, FileHelperError, SymlinkDeniedError

_ID_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
_RESERVED_IDS = frozenset({"overlays", "runs", "steps", "functions"})


class WorkflowStorageError(ValueError):
    """A workflow storage directory is symlinked or has the wrong type."""


def _validate_directories(files: FileHelper) -> None:
    """Check storage without creating directories or following child symlinks."""
    for suffix in (
        ".specify",
        ".specify/workflows",
        ".specify/workflows/runs",
    ):
        try:
            if not files.directory_exists(suffix):
                return
        except SymlinkDeniedError as exc:
            raise WorkflowStorageError(f"Refusing to use symlinked {suffix} path") from exc
        except NotADirectoryError as exc:
            raise WorkflowStorageError(f"{suffix} path exists but is not a directory") from exc


def validate_workflow_storage(project_root: Path) -> None:
    with FileHelper(project_root) as files:
        _validate_directories(files)


def is_workflow_id(value: object) -> bool:
    return (
        isinstance(value, str)
        and value not in _RESERVED_IDS
        and _ID_PATTERN.fullmatch(value) is not None
    )


def read_local_workflow(project_root: Path, workflow_id: str) -> tuple[Path, str]:
    """Read an exact local workflow ID without following project storage links."""
    if not is_workflow_id(workflow_id):
        raise WorkflowStorageError(f"Invalid workflow ID: {workflow_id!r}")
    relative = Path(".specify", "workflows", workflow_id, "workflow.yml")
    try:
        with FileHelper(project_root) as files:
            _validate_directories(files)
            return project_root / relative, files.read_text(relative)
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise FileNotFoundError(f"Workflow {workflow_id!r} not found") from exc
    except (FileHelperError, OSError, UnicodeError) as exc:
        raise WorkflowStorageError(f"Cannot read workflow {workflow_id!r}: {exc}") from exc


def local_workflow_ids(project_root: Path) -> list[str]:
    """Enumerate candidate workflow IDs without following storage links."""
    with FileHelper(project_root) as files:
        _validate_directories(files)
        directory = ".specify/workflows"
        if not files.directory_exists(directory):
            return []
        return [entry.name for entry in files.iterdir(directory, select=is_workflow_id)]
