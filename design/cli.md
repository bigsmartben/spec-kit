# Core CLI architecture

The package exports `speckit` and `speckit-install`. They are invoked through
`uvx`; project and user installs do not add commands to `PATH`.
See the [target design](core-workflow-only.md) for the public inventory.

## Ownership

- `__init__.py` constructs the root Typer app and registers `check`, `version`,
  `core`, and `workflow`. `core/installer_cli.py` owns the independent
  global Skill installer.
- Each registered command lives in `command_<name>.py` in its owning package.
  `core/_commands.py` and `workflows/_commands.py` register their groups and
  contain related CLI helpers. Avoid re-exporting individual commands.
- The adapters own argument parsing, project selection, rendering and exit
  codes. Core installation, workflow/step logic, and data contracts live in
  [domain modules](shared.md).
- Workflow YAML IDs resolve inside `.specify/workflows/`. Explicit YAML paths
  use the selected run root, or the working directory when no project exists.
  Reads and writes must follow the [file policy](file-helper.md).

`--json` replies contain one JSON result on stdout; diagnostics belong on
stderr. Commands that return a failed run can emit its state on stdout with
a nonzero exit code. JSON run/resume/complete never prompt at a gate.

## Tests

Mirror command paths in `tests/specify_cli/`. Test parsing, project routing,
machine-readable results, and exit codes at the CLI boundary. Test engine
transitions directly; use one cross-process test against the built wheel
to verify entry points, assets, and the Harness protocol.
