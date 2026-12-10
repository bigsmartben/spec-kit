"""Import boundary between retained Core code and removed subsystems.

Retained modules may only import removed subsystems through edges listed in
``ALLOWED_EDGES``. The allowlist only shrinks during the Core Workflow-only
migration and is empty once it completes.
"""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "src" / "specify_cli"

# Top-level ``specify_cli`` modules and packages outside the Core boundary.
REMOVED = frozenset(
    {
        "_agent_config",
        "_download_security",
        "_init_options",
        "_installed_info_json",
        "_installed_list_json",
        "_invocation_style",
        "agents",
        "artifacts",
        "authentication",
        "bundler",
        "bundles",
        "catalogs",
        "command_init",
        "command_mcp",
        "events",
        "extensions",
        "integration_runtime",
        "integration_state",
        "integration_status",
        "integrations",
        "mcp_server",
        "mcp_version",
        "presets",
        "selfs",
    }
)

# Retained module (dotted path below ``specify_cli``) -> removed targets.
ALLOWED_EDGES: dict[str, frozenset[str]] = {
    "__init__": frozenset(
        [
            "_agent_config",
            "_init_options",
            "artifacts",
            "bundles",
            "command_init",
            "command_mcp",
            "events",
            "extensions",
            "integrations",
            "presets",
            "selfs",
        ]
    ),
    "_file_policy": frozenset(["_init_options", "integrations"]),
    "_utils": frozenset(["_download_security"]),
    "_version": frozenset(["_download_security", "authentication", "selfs"]),
    "command_check": frozenset(["_agent_config", "integrations"]),
    "shared_infra": frozenset(["integrations"]),
    "workflows._archive_install": frozenset(["authentication"]),
    "workflows._command_resume_flow": frozenset(["integrations"]),
    "workflows._commands": frozenset(["_download_security", "authentication"]),
    "workflows._execution": frozenset(["integrations"]),
    "workflows.catalog": frozenset(["_download_security"]),
    "workflows.catalog._domain": frozenset(
        ["_download_security", "authentication", "integrations"]
    ),
    "workflows.catalog._versions": frozenset(["_download_security"]),
    "workflows.command_add": frozenset(["authentication"]),
    "workflows.command_definition": frozenset(["_installed_list_json"]),
    "workflows.command_run": frozenset(["integrations"]),
    "workflows.engine": frozenset(["integration_state", "integrations"]),
    "workflows.overlay.operations": frozenset(["extensions"]),
    "workflows.overlay.schema": frozenset(["extensions"]),
    "workflows.step._capture": frozenset(["integrations"]),
    "workflows.step._dispatch_settings": frozenset(["integrations"]),
    "workflows.step.catalog": frozenset(["_download_security"]),
    "workflows.step.catalog._domain": frozenset(["_download_security", "authentication"]),
    "workflows.step.command": frozenset(["integrations"]),
    "workflows.step.command_add": frozenset(["authentication"]),
    "workflows.step.init": frozenset(["_agent_config"]),
    "workflows.step.prompt": frozenset(["integrations"]),
}


def _module_name(path: Path) -> str:
    rel = path.relative_to(PACKAGE_ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _top_level(module: str) -> str:
    return module.split(".", 1)[0] if module else ""


def _imported_top_levels(path: Path, module: str) -> set[str]:
    is_package = path.name == "__init__.py"
    package = module.split(".") if is_package else module.split(".")[:-1]
    if module == "":
        package = []
    found: set[str] = set()
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)]
                target = ".".join([*base, *([node.module] if node.module else [])])
                if target:
                    found.add(_top_level(target))
                else:
                    found.update(alias.name for alias in node.names)
            elif node.module and node.module.startswith("specify_cli."):
                found.add(_top_level(node.module[len("specify_cli.") :]))
            elif node.module == "specify_cli":
                found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("specify_cli."):
                    found.add(_top_level(alias.name[len("specify_cli.") :]))
    return found


def current_edges() -> dict[str, frozenset[str]]:
    edges: dict[str, frozenset[str]] = {}
    for path in sorted(PACKAGE_ROOT.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        module = _module_name(path)
        if _top_level(module) in REMOVED:
            continue
        targets = _imported_top_levels(path, module) & REMOVED
        if targets:
            edges[module or "__init__"] = frozenset(targets)
    return edges


def test_retained_code_adds_no_new_edges_into_removed_subsystems() -> None:
    edges = current_edges()
    unexpected = {
        module: sorted(targets - ALLOWED_EDGES.get(module, frozenset()))
        for module, targets in edges.items()
        if targets - ALLOWED_EDGES.get(module, frozenset())
    }
    assert unexpected == {}


def test_allowlist_has_no_stale_edges() -> None:
    edges = current_edges()
    stale = {
        module: sorted(targets - edges.get(module, frozenset()))
        for module, targets in ALLOWED_EDGES.items()
        if targets - edges.get(module, frozenset())
    }
    assert stale == {}
