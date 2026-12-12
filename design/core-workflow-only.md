# Core Workflow-Only Target Architecture

## Status

This document records the agreed restructuring target for Spec Kit.

The target is not to redesign Spec-Driven Development (SDD), simplify its
workflow, or replace its workflow engine. The current core workflow is a frozen
behavioral baseline.

The resolved design decisions are recorded in [Design Decisions](#design-decisions).
All decisions are confirmed by the owner. The phased delivery plan is in
[Core Workflow-Only Migration Plan](core-workflow-only-migration.md).

## Goal

Refactor Spec Kit into a Core Workflow product:

- preserve the current core workflow's SDD semantics, commands, artifacts,
  scripts, dependencies, behavior, and user experience, within the
  [Freeze Boundary](#freeze-boundary);
- retain the Spec Kit workflow engine, including its state model and lifecycle;
- remove community distribution and Harness-specific implementation from Core;
- ship no user-facing system command: there is no `specify` command on `PATH`,
  and the Core engine runs on demand through `uvx`, as described in
  [Distribution and Invocation](#distribution-and-invocation);
- use a global `speckit-init` Skill, executed inside the target Harness, to
  perform project onboarding and generate any Harness-local connection needed.

In short:

> Core defines and executes the existing Spec Kit workflow. A Harness executes
> the Skills and supplies the tools. `speckit-init` connects them.

## Non-goals

The refactor must not:

- change or simplify the current `specify -> review gate -> tasks -> implement`
  main workflow;
- remove or merge any current core instruction;
- change current command names or handoff relationships;
- redesign the Specify, Task, or Implement responsibilities;
- replace the Spec Kit workflow engine with Harness-owned orchestration;
- move Harness-specific adapter code into Core;
- reinterpret an extension, preset, bundle, integration, or community package
  as a core dependency.

## Frozen Core Scope

The following capability set is part of Core and must be preserved:

| Instruction | Core responsibility |
| --- | --- |
| `constitution` | Establish and update project governance and principles. |
| `specify` | Create and freeze the feature requirement contract. |
| `clarify` | Resolve ambiguity without changing accepted phase boundaries. |
| `checklist` | Generate requirements-quality review checks. |
| `tasks` | Derive traceable work packages from the frozen contract. |
| `analyze` | Check contract, task, and project consistency. |
| `implement` | Execute work packages and UAT, recording evidence. |
| `converge` | Detect and resolve remaining contract-aligned work. |

The implementation must also preserve everything required by these
instructions, including:

- `workflows/speckit/workflow.yml`;
- the existing workflow sequence, dependencies, and expressions;
- current core Skill contents and handoffs;
- `spec.md`, `prototype.html`, `quickstart.md`, and `tasks.md` contracts;
- the core artifact templates;
- prerequisite, path-resolution, and template-resolution scripts;
- constitution and feature state;
- the implementation and UAT evidence expected by the current instructions;
- every core command-to-template-to-script dependency.

## Freeze Boundary

"Unchanged" means unchanged SDD semantics, not byte-identical files. Current
core assets also carry hooks into the community and integration subsystems that
this restructuring removes; those hooks are the only content that may change.

Frozen:

- the eight command names and their `speckit.<name>` operation names;
- the `speckit` workflow's step ids, order, command references, gate message,
  gate options, `verdict_input`, and `on_reject` behavior;
- every instruction in the eight command templates, other than the removable
  blocks listed below;
- the `spec.md`, `prototype.html`, `quickstart.md`, `tasks.md`, constitution,
  and checklist artifact templates;
- the arguments, environment variables, exit codes, and JSON output of the
  Bash, PowerShell, and Python core scripts;
- the handoff relationships declared in command frontmatter.

Removable, because they exist only to connect Core to removed subsystems:

- the "Check for extension hooks" blocks (`before_*` and `after_*`) and every
  `.specify/extensions.yml` reference in the command templates;
- the note in `specify.md` that a `before_specify` hook from the git extension
  creates the feature branch;
- the `.specify/presets/<id>/templates/` and
  `.specify/extensions/<id>/templates/` layers of template resolution. The
  project-local `.specify/templates/overrides/` layer and the Core template
  layer remain;
- `requires.integrations`, `inputs.integration`, and per-step `integration:`
  fields in `workflows/speckit/workflow.yml`. Removing them bumps the workflow
  `version`; its `id`, steps, and usage stay the same;
- recovery hints in script error messages that name removed commands or
  layers, such as `run 'specify init'` and the presets/extensions locations in
  the `setup-tasks` scripts. They point to `speckit-init` instead. Exit codes
  and JSON output stay unchanged.

Every removal must keep the Bash, PowerShell, and Python script variants in
parity.

## Workflow Engine Boundary

The Spec Kit workflow engine remains a first-class Core component. It continues
to own deterministic orchestration:

- workflow parsing and validation;
- step registration and execution;
- expression evaluation;
- step ordering and dependencies;
- gate prompting, rejection, and approval;
- pause, checkpoint, resume, gate `on_reject: retry`, and interruption;
- loop-step (`while`, `do-while`) continuation and termination;
- step status, failure propagation, and run state;
- structured results required by later steps;
- the Harness handoff request and outcome records defined in
  [Harness Execution Protocol](#harness-execution-protocol).

The `speckit` workflow runs `implement` as a single command step; the
Implement command's internal task loop belongs to the Implement Skill. The
engine keeps its general loop capability but does not add a new loop to the
frozen workflow.

Retained built-in step types: `command`, `prompt`, `gate`, `shell`, `if`,
`switch`, `while`, `do-while`, `fan-out`, `fan-in`, and `workflow`.

Removed step types and mechanisms: `init` (runs integration scaffolding),
`github`, `slot` and workflow overlays (project extension points), workflow
function plugins, step and workflow catalogs, and installable step and
workflow packages.

The engine executes logical commands such as:

```text
speckit.constitution
speckit.specify
speckit.clarify
speckit.checklist
speckit.tasks
speckit.analyze
speckit.implement
speckit.converge
```

These are stable Core operation names. They are not Agent or Harness names.

## Harness Boundary

Core must not contain code that knows how to:

- install into a particular Harness;
- discover a particular Agent command directory;
- translate arguments for a particular Agent CLI;
- dispatch a process for a particular Harness;
- migrate one Harness's historical layout;
- render a Skill into every supported Agent format;
- model a Harness's events, prompts, or lifecycle.

The target Harness is responsible for:

- exposing Skills to its agent;
- running the requested Skill;
- providing its native model, tool, shell, filesystem, and permission model;
- returning a structured step outcome to the workflow engine.

The workflow engine remains the state machine. It decides what should happen
next; the Harness performs the requested work.

```text
Core Workflow Engine
    -> requests a stable Core command/Skill
Harness
    -> executes the Skill with its native capabilities
Harness
    -> returns status, output, and evidence
Core Workflow Engine
    -> checkpoints the result and advances, pauses, retries, or fails
```

## Harness Execution Protocol

Core never starts an agent process. The Harness drives the run, and the engine
hands work to it through persisted requests. In this section, `<engine>` is the
pinned engine invocation `uvx --from <source> speckit` defined in
[Distribution and Invocation](#distribution-and-invocation).

1. `<engine> workflow run speckit --input spec=... --json` starts a run. The
   engine executes until a step needs a Harness or a human, checkpoints the run,
   and returns `status: paused` with one pending request.
2. A `command` or `prompt` step produces a **step request** instead of
   dispatching:

   ```json
   {
     "request_id": "<uuid>",
     "run_id": "<run id>",
     "step_id": "tasks",
     "kind": "command",
     "operation": "speckit.tasks",
     "skill": "speckit-tasks",
     "args": "<resolved args>",
     "attempt": 1
   }
   ```

   A `prompt` step uses `kind: prompt` and a resolved `prompt` field instead of
   `operation` and `skill`.
3. The Harness runs the requested Skill with its native capabilities, then
   records the outcome:

   ```text
   <engine> workflow complete <run_id> --request <request_id> \
     --status completed|failed [--output-file <file>] [--evidence <path>]...
   ```

   The engine validates that the request is the run's current pending request,
   stores `status`, `output`, `evidence`, and `error` as the step result
   (`steps.<id>.output` in expressions), checkpoints, and continues until the
   next pause or the end of the run.
4. A gate pauses exactly as today. The Harness shows the gate message to the
   user and passes only the user's decision back with
   `<engine> workflow resume <run_id> --input <verdict_input>=<option>`.
5. `<engine> workflow next <run_id> --json` reprints the current pending
   request, gate or step, so an interrupted Harness session can continue.

Protocol rules:

- Request ids are single-use. A stale, duplicate, or mismatched `complete`
  fails without changing run state.
- A `failed` outcome follows the existing step failure propagation.
- The engine stores evidence paths as given; it does not judge Implement
  completion. Tests, UAT, and recorded evidence remain the basis for that.
- Core holds no Harness names, invocation prefixes, or launch commands. A
  generic process launcher is out of scope for this restructuring.

## Skill Rendering

Core renders the eight command templates deterministically into one
Harness-neutral Skill set that follows the open Agent Skills layout:
`speckit-<name>/SKILL.md`.

- The script variant (`sh`, `ps`, or `py`) is chosen at installation, and
  `{SCRIPT}` is resolved from the template frontmatter.
- `scripts/` and `templates/` paths are rewritten to `.specify/` paths.
- `$ARGUMENTS` stays as the generic argument placeholder.
- `__SPECKIT_COMMAND_<NAME>__` references resolve to the neutral skill name
  `speckit-<name>`, without a Harness-specific invocation prefix.
- Frontmatter contains `name`, `description`, and Core provenance metadata.
  Command handoffs are preserved as Core-owned data and rendered into the
  Skill without a Harness-specific format.

The rendered SDD Skills do not call the engine; they call only the `.specify/`
scripts. `speckit-init` places the rendered Skills; it does not re-render or
rewrite them. Rendering is covered by deterministic tests.

## Distribution and Invocation

Spec Kit installs no system command. Users never run `uv tool install`, and no
`specify` or `speckit` command is placed on `PATH`. The `specify` console
script is removed from the package.

The package still declares two console scripts, used only through `uvx`:

| Entry point | Purpose |
| --- | --- |
| `speckit-install` | Host bootstrap: write the global `speckit-init` Skill. |
| `speckit` | Core engine and Core operations, called by `speckit-init` and by the Harness during a workflow run. |

**Host bootstrap.** The only manual step on a host machine is:

```text
uvx --from <source> speckit-install [--dest <dir>]
```

- `<source>` is the package source. The personal fork is not published to
  PyPI, where `specify-cli` belongs to `upstream`, so `<source>` is a Git URL
  such as `git+https://github.com/bigsmartben/spec-kit@v<version>`.
- `--dest` defaults to `~/.agents/skills/`, the open Agent Skills user
  location. Users whose Harness reads another global Skill directory pass it
  with `--dest`. Core does not know any Harness-specific directory.
- `speckit-install` writes `<dest>/speckit-init/SKILL.md` and bakes in a
  **pinned source**: the Git URL and resolved commit from the package's PEP 610
  `direct_url.json`. If the source cannot be resolved, for example from a
  local wheel, `--source <spec>` is required.
- Re-running `speckit-install` with a newer `<source>` upgrades the global
  Skill. It never touches projects.

**Engine invocation.** Every engine and Core call uses the pinned source:

```text
<engine> = uvx --from <pinned source> speckit
```

| Command | Purpose |
| --- | --- |
| `<engine> version` | Report the Core version and pinned source. |
| `<engine> check` | Check Core prerequisites (`uv`, `git`, and a script runtime), without Agent CLIs. |
| `<engine> core install` | Materialize `.specify/` (templates, scripts, workflow, memory) and the rendered Skill set into `.specify/skills/`, and record the pinned source in the Core manifest. |
| `<engine> core status` | Report installed, modified, and missing Core files against the manifest. |
| `<engine> core uninstall` | Remove unmodified Core-managed files, keeping user-modified files unless forced. |
| `<engine> workflow run / resume / status / list / info` | Existing engine commands, without integration options. |
| `<engine> workflow next / complete` | Harness handoff commands. |

Version rules:

- A project records its pinned source in `.specify/core.json`. All engine calls
  for that project use the recorded source, so the engine version always
  matches the installed Core assets.
- A newer global `speckit-init` upgrades a project only when the user runs it
  in that project and approves the upgrade, which re-runs `core install`.
- Pins use the resolved commit, so `uvx` can reuse its cache without network
  access after the first run.

The current `specify` command and its `init`, `integration`, `extension`,
`preset`, `bundle`, `workflow add/remove/update/search/enable/disable`,
`workflow catalog`, `workflow step`, artifact inventory, events, `mcp`, and
`self` commands are removed. The `.specify/` project directory name is an
artifact path, not a command, and stays unchanged.

## `speckit-init` Skill

Harness onboarding is performed by the global `speckit-init` Skill inside the
target Harness. It is the only Harness-facing onboarding mechanism.

`speckit-init` must:

1. Inspect the target Harness's native Skill and project conventions.
2. Inspect the target project's existing agent instructions and repository
   structure.
3. Confirm that the Harness can run shell commands and that `<engine> check`
   passes.
4. Run `<engine> core install` to materialize the Core Workflow definition,
   templates, scripts, and the complete rendered Core Skill set, without
   omitting optional core instructions. It must not copy these files itself.
5. Expose the rendered Skills in the Harness's native Skill location, by copy
   or link as the Harness supports.
6. Write the Harness-side guide for the
   [Harness Execution Protocol](#harness-execution-protocol): how this
   Harness runs a step request and reports it with `<engine> workflow complete`,
   using the project's pinned source.
7. Generate only the local mapping needed between stable Core operation names
   and Skills in that Harness. Core never reads this mapping.
8. Preserve Harness-specific mapping and launch details inside the target
   project.
9. Avoid overwriting unrelated user or Harness configuration.
10. Preserve existing user customizations unless the user explicitly approves
    replacement.
11. Validate each core instruction, the main workflow, gate behavior,
    checkpoint/resume, and one handoff round trip through
    `<engine> workflow complete`.
12. Produce an onboarding report and any recovery/removal information.

The Skill may generate a local connection configuration, but that configuration
must not become a Core-owned integration registry or adapter framework.

The `speckit-init` Skill source lives in the Core package. Users obtain it
only through the host bootstrap in
[Distribution and Invocation](#distribution-and-invocation).

## Dependency Rule

If a file, script, template, model, or workflow component is required for a
current Core instruction to preserve its behavior, it remains in Core.

If a component exists only to discover, download, install, render, migrate,
upgrade, or execute a contribution for a particular external ecosystem, it is
outside Core.

## Components to Preserve

The retained package contains only the following logical components:

```text
spec-kit-core/
  workflow-engine/
  workflows/
    speckit/
      workflow.yml
  skills/
    constitution/
    specify/
    clarify/
    checklist/
    tasks/
    analyze/
    implement/
    converge/
  templates/
  scripts/
  contracts/
```

The `speckit-init` Skill is retained as the generic onboarding entry point:

```text
skills/
  speckit-init/
    SKILL.md
```

They map to repository paths as follows:

| Logical component | Repository path |
| --- | --- |
| `workflow-engine/` | `src/specify_cli/workflows/` (engine, expressions, retained steps, run commands) |
| `speckit` and `speckit-install` entry points, Core operations | `src/specify_cli/` (`command_check.py`, `command_version.py`, new `core/`) |
| `workflows/speckit/` | `workflows/speckit/` |
| `skills/<command>/` | `templates/commands/*.md`, rendered by Core at installation |
| `skills/speckit-init/` | `skills/speckit-init/SKILL.md` |
| `templates/` | `templates/*-template.md` |
| `scripts/` | `scripts/bash/`, `scripts/powershell/`, `scripts/python/` |
| `contracts/` | Step request and outcome schemas, Core manifest format |

## Components to Remove from Core

The following are outside the target Core boundary:

- community extensions and their catalogs;
- presets and preset composition/distribution;
- bundles and bundle catalogs;
- community workflow-step packages and their catalogs;
- built-in and external Agent/Harness integrations;
- Agent-specific Skill rendering and migration;
- Agent CLI discovery, option translation, and process dispatch;
- integration install, use, switch, upgrade, and uninstall;
- extension hooks and extension event integration;
- extension/preset resource registries;
- MCP server and MCP adapters;
- `self` installation and upgrade commands;
- authentication systems used only for external catalogs or downloads;
- remote catalog fetching, verification, caching, and installation;
- global integration state;
- command layout migration across many Agent products;
- the bundled `git`, `agent-context`, `assess`, `bug`, and `github`
  extensions, the `lean` and `constitution-sync` presets, and the `bugfix`
  and `assess` workflows;
- the artifact inventory (`artifacts/`) and extension events (`events/`);
- the `init`, `github`, and `slot` step types, workflow overlays, and workflow
  function plugins.

The git extension is not installed by default today, so removing it does not
change default Core behavior. Feature-branch creation remains a user or
Harness responsibility.

Community or Harness-specific work may exist outside Core in the future, but it
must not become a dependency of the Core Workflow.

## Reliability Model

Core reliability comes from four separate mechanisms:

| Concern | Source of reliability |
| --- | --- |
| Workflow sequence, state, pause, resume, retry, and failure | Spec Kit workflow engine |
| File paths, prerequisites, and template resolution | Deterministic Core scripts |
| SDD phase semantics and agent guidance | Core Skills |
| Specification acceptance and unresolved ambiguity | Human review gate and explicit user decisions |

Skill instructions are not treated as a replacement for deterministic workflow
state or project-native verification. Tests, UAT, repository checks, and
recorded evidence remain the observable basis for Implement completion.

## Invariants

Every restructuring change must preserve these invariants:

1. All eight core instructions remain available.
2. The existing main workflow and command names remain unchanged.
3. The workflow engine remains responsible for state transitions and resume;
   the Harness never advances a run except through the handoff protocol.
4. `speckit-init` is the only generic Harness onboarding mechanism, and no
   Spec Kit command is installed on `PATH`.
5. Core contains no Harness-specific adapter implementation.
6. Core contains no community extension, preset, bundle, or integration
   dependency.
7. A core command retains every template, script, and contract required for its
   existing behavior.
8. Removing Harness and community code does not change Core SDD semantics.
9. An installation completed by `speckit-init` can run every core instruction.
10. The user-facing Specify review gate remains the human governance boundary.

## Acceptance Criteria

The restructuring is complete only when:

- the current Core Workflow runs without any Agent/Harness integration package;
- the current core instruction set is fully available after `speckit-init`;
- on a host with only `uv` and `git`, `uvx --from <source> speckit-install`
  followed by `speckit-init` onboards a project, and no Spec Kit command is
  added to `PATH`;
- `workflow.yml` retains its workflow content and usage within the
  [Freeze Boundary](#freeze-boundary);
- workflow gate, checkpoint, resume, retry, and failure behavior remain intact;
- a full `speckit` run completes through the Harness Execution Protocol, with
  gate approval, gate rejection, interruption and resume, and a failed step
  covered by automated tests;
- Core rendering produces the complete eight-Skill set deterministically for
  each script variant;
- all current core templates and required scripts are available;
- Core import and packaging succeed without extension, preset, bundle,
  integration, catalog, authentication, MCP, or self-upgrade modules;
- a target Harness can install the package through `speckit-init` without
  requiring Spec Kit to contain Harness-specific Python code;
- onboarding never requires modifying or overwriting unrelated user
  configuration silently;
- no community or Harness-specific implementation is required to execute the
  Core Workflow.

## Design Decisions

| # | Decision | State |
| --- | --- | --- |
| D1 | Harness drives execution through the handoff protocol; Core never launches agent processes. | *confirmed* |
| D2 | The freeze covers SDD semantics; hook blocks, preset/extension template layers, workflow integration fields, and recovery hints naming removed commands may be removed. | *confirmed* |
| D3 | Core renders one Harness-neutral Skill set; `speckit-init` only places it. | *confirmed* |
| D4 | No system command. `uvx --from <source> speckit-install` writes the global `speckit-init` Skill (default `~/.agents/skills/`); the engine runs on demand as `uvx --from <pinned source> speckit` with `version`, `check`, `core`, and the run-time `workflow` commands. | *confirmed* |
| D5 | Only the `speckit` workflow and the general built-in step types listed above are retained. | *confirmed* |
| D6 | Delivery is phased on the personal fork; this fork permanently diverges from `upstream`. | *confirmed* |

## Relationship to Other Design Documents

This document is the target for the restructuring. As phases land:

- `integration.md`, `mcp.md`, `extension.md`, and `catalogs.md` describe removed
  subsystems and are deleted with them;
- `workflow-step.md` is reduced to the retained built-in step types and the
  handoff protocol;
- `shared.md`, `cli.md`, and `file-helper.md` are updated to the retained
  command surface;
- `AGENTS.md`, `CONTRIBUTING.md`, and `.github/copilot-instructions.md` stop
  indexing removed design documents.

Until a phase lands, the existing documents remain authoritative for the code
they describe.

## Final Architecture Statement

> Preserve the complete current Core Workflow and its engine. Remove all
> community distribution and Harness integration subsystems. Install no system
> command. Use the global `speckit-init` Skill, executed by the target Harness,
> to perform onboarding and generate only the minimum project-local connection.
