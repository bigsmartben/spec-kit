# Core application architecture

The Core package separates installation, deterministic orchestration, and
Harness execution. The [Core-only target](core-workflow-only.md) owns the
scope and the frozen SDD semantics.

- `core/` owns rendering, pinned source resolution, managed-file manifests,
  and install/status/uninstall. It materializes the same assets from either
  an editable checkout or the installed wheel. It does not read or write
  Harness-managed files.
- `workflows/` owns YAML validation, typed inputs, run state, deterministic
  step execution, expression evaluation, and checkpoint compatibility.
  State and saved definitions remain the engine's durable authority.
- The CLI is an adapter. Keep semantic operations below Typer and Rich.
  Use explicit project roots and pass typed parameters and outcomes instead
  of coupling private APIs to CLI context.
- The Harness is a client of the CLI and the
  [request/outcome contracts](../contracts/). It owns native permissions,
  prompting cadence, Skill execution, and placement of any local mapping.
  It does not decide which step the engine runs next.

Keep queries read-only. Validate every completion against the pending
occurrence before replacing its checkpoint; reject stale or malformed
results rather than treating them as completed. New side effects must
respect [scoped file access](file-helper.md) and write explicit errors on failure.
