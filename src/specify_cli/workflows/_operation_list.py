"""Discover workflow definitions from project files, without a registry."""

from pathlib import Path

from ._storage import local_workflow_ids
from .engine import WorkflowDefinition, load_workflow_id


def list_workflows(project_root: Path) -> tuple[list[WorkflowDefinition], list[str]]:
    definitions: list[WorkflowDefinition] = []
    warnings: list[str] = []
    for workflow_id in local_workflow_ids(project_root):
        try:
            definitions.append(load_workflow_id(project_root, workflow_id))
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as exc:
            warnings.append(f"Skipping workflow {workflow_id!r}: {exc}")
    return definitions, warnings
