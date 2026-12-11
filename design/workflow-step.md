# Workflow step design

The engine exposes a fixed registry of built-ins. Step modules under
`src/specify_cli/workflows/step/` implement `StepBase`, and
`workflows/__init__.py` registers them explicitly. No project files or packages
can register step types or expression functions.

## Execution contract

- `validate(config)` reports authoring errors before a CLI run begins.
- `execute(config, context)` returns a typed `StepResult`. Step objects are
  shared across concurrent workers; keep them stateless and keep run data
  in `StepContext` or the engine's persisted occurrence records.
- `command` and `prompt` return a paused Harness request, never a subprocess.
  `gate` prompts only in interactive mode or reads a declared verdict input;
  `shell` runs explicitly authored shell commands. Core must not add
  Harness-specific command building or dispatch.
- `if`, `switch`, `while`, `do-while`, `fan-out`, `fan-in`, and `workflow`
  use the execution tree for branching, iteration, scoped calls, and replay.
  The engine checkpoints the bound child definition and private inputs
  before executing a call. Imported definitions are not live dependencies
  once bound. Preserve scoped results during resume.
- There is one outstanding Harness request per run. Do not hand off a command
  or prompt from a fan-out occurrence: the engine cannot represent multiple
  pending requests on that run.

When modifying a built-in, verify successful execution, invalid configuration
and inputs, and pause/resume behavior when applicable. See the
[user-facing step reference](../docs/workflow-steps/types.md).
