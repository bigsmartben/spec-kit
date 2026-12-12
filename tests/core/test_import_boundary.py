"""Core must not reference removed distribution or dispatch packages."""

import ast
from importlib.util import resolve_name
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "src" / "specify_cli"
REMOVED = {
    "_agent_config", "_download_security", "_init_options", "_installed_list_json",
    "agents", "artifacts", "authentication", "bundles", "catalogs", "command_init",
    "events", "extensions", "integrations", "integration_runtime", "integration_state",
    "mcp_server", "presets", "selfs", "shared_infra", "workflows.catalog",
    "workflows.function", "workflows.overlay", "workflows.step.catalog",
    "workflows.step.github", "workflows.step.init", "workflows.step.slot",
}


def import_targets(node, package):
    if isinstance(node, ast.Import):
        yield from (alias.name for alias in node.names)
    elif isinstance(node, ast.ImportFrom):
        module = "." * node.level + (node.module or "")
        module = resolve_name(module, package) if node.level else module
        yield module
        yield from (f"{module}.{alias.name}" for alias in node.names)


def test_core_has_no_imports_from_removed_subsystems():
    edges = set()
    for path in SOURCE.rglob("*.py"):
        relative = path.relative_to(SOURCE)
        package = ".".join(("specify_cli", *relative.parent.parts))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for target in import_targets(node, package):
                target = target.removeprefix("specify_cli.")
                if any(target == name or target.startswith(f"{name}.") for name in REMOVED):
                    edges.add((relative.as_posix(), target))
    assert not edges
