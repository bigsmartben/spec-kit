# Core Workflow-Only Migration Plan

## Status

Delivery plan for [Core Workflow-Only Target Architecture](core-workflow-only.md).
It implements the confirmed design decisions D1 to D6 in that document.
Changing any decision requires revising the affected phases before work starts.

## Strategy

- Add before removing. New Core seams (renderer, installer, handoff protocol)
  land and are tested while the old paths still work. Deletion comes after the
  replacement is proven.
- One phase is one focused branch and one pull request against
  `bigsmartben/spec-kit` `main`, following
  [Branch naming](../CONTRIBUTING.md#branch-naming) and
  [Agent-authored Git and review activity](../CONTRIBUTING.md#agent-authored-git-and-review-activity).
  `upstream` is never targeted.
- Every phase keeps `main` releasable. The full suite, `ruff`, and
  `git diff --check` must pass before merge.
- A phase may be split into several pull requests when its diff is too large to
  review, but no pull request may mix additive work with deletion.
- Before Phase 0 merges, tag the current personal `main` as `pre-core-only` so
  the full pre-restructuring product stays recoverable.

## Current Coupling Inventory

The only edges from retained code into removed subsystems are:

| Retained module | Depends on | Resolved in |
| --- | --- | --- |
| `workflows/step/command`, `workflows/step/prompt`, `workflows/step/_capture.py`, `workflows/step/_dispatch_settings.py`, `workflows/_execution.py` | `integrations` dispatch, capture, dispatch settings | Phase 2, Phase 5 |
| `workflows/engine.py` | `integration_state`, `integrations.base`, `load_installed_integrations` | Phase 2, Phase 5 |
| `workflows/command_run.py`, `workflows/command_resume.py` | `IntegrationInstallError` | Phase 5 |
| `workflows/_commands.py`, `workflows/_package_install.py` | `shared_infra` locks and SHA verification, `authentication`, `_download_security` | Phase 1, Phase 4 |
| `workflows/overlay/*` | `extensions.normalize_priority` | Phase 4 (overlay removed) |
| `workflows/catalog/*`, `workflows/step/catalog/*`, `workflows/command_add.py` | `authentication`, `_download_security`, `integrations._file_changes` | Phase 4 (removed) |
| `workflows/command_definition.py` | `_installed_list_json` | Phase 4 |
| `shared_infra.py` | `integrations.base`, `integrations.manifest`, `integrations._file_changes` | Phase 1 |
| `command_check.py` | `integrations`, `_agent_config` | Phase 5 |
| `_file_policy.py` | `integrations`, `_init_options` | Phase 1 |

Skill rendering today lives in `IntegrationBase.process_template`,
`SkillsIntegration.setup`, and `CommandRegistrar` path rewriting
(`src/specify_cli/agents.py`).

## Phase 0: Baseline and Guardrails

Branch: `chore/core-only-baseline`

- Add `tests/core/test_core_invariants.py`:
  - the eight command templates exist, with their current `scripts:` variants
    and handoffs;
  - `workflows/speckit/workflow.yml` step ids, order, command references, and
    gate fields;
  - the artifact template set.
- Snapshot the frozen instruction text: store a normalized copy of each command
  template with the removable hook blocks stripped. Phase 3 must reproduce it
  exactly.
- Snapshot the output of the base `SkillsIntegration.setup` for `sh`, `ps`,
  and `py`, using an integration that overrides neither `setup` nor
  `post_process_skill_content`. It is the parity reference for the Phase 1
  renderer.
- Add `tests/core/test_import_boundary.py`: it lists the modules that must not
  be imported by retained code. During migration it allowlists the edges in
  the coupling inventory and fails on any new edge.

Exit: snapshots and guard tests pass on unchanged code.

## Phase 1: Core Seams (additive)

Branch: `feat/core-renderer-installer`

- Create `src/specify_cli/core/`:
  - `render.py`: neutral Skill rendering extracted from `process_template` and
    `SkillsIntegration.setup`, with D3 reference resolution. Integrations call
    it, so their output does not change.
  - `manifest.py`, `file_changes.py`, `locks.py`: Core-owned copies of the
    manifest, file-change, and project-lock helpers. `shared_infra.py` and
    `integrations` re-export them, so behavior does not change.
  - `install.py`: shared operation for `core install / status / uninstall`,
    following [shared.md](shared.md). `core install` records the pinned
    source in `.specify/core.json`.
  - `source.py`: resolve the pinned source from the package's PEP 610
    `direct_url.json` (Git URL and commit), with an explicit `--source`
    fallback.
- Add the `speckit` console script, reusing the existing Typer app, and the
  `core` command group (`install`, `status`, `uninstall`) in `command_core.py`,
  following [cli.md](cli.md), with mirrored tests. The `specify` console script
  stays until Phase 5.
- Add the `speckit-install` console script: write
  `<dest>/speckit-init/SKILL.md`, default `~/.agents/skills/`, with the pinned
  source baked in.
- Add `skills/speckit-init/SKILL.md` and package it in `pyproject.toml`.
- Tests:
  - renderer parity against the Phase 0 snapshot, except neutral command
    references;
  - install into an empty directory, re-install that preserves user edits,
    status, and uninstall;
  - `speckit-install` default and `--dest` targets, source resolution from a
    Git `direct_url.json`, and failure without a resolvable source or
    `--source`;
  - path traversal and symlink rejection, reusing existing safety cases.

Exit: `uvx --from <local checkout> speckit-install` and
`uvx --from <local checkout> speckit core install` produce a usable global
Skill, `.specify/`, and Skill set while `specify init` still works.

## Phase 2: Harness Execution Protocol (additive)

Branch: `feat/workflow-harness-handoff`

- Add a step-request record to run state, and pending-request handling to the
  engine.
- `command` and `prompt` steps emit a step request and pause when the run uses
  handoff mode. Handoff mode is the default for projects without an installed
  integration; existing integration dispatch stays available until Phase 5.
- Add `workflow next` and `workflow complete` to `src/specify_cli/workflows/`
  as `command_next.py` and `command_complete.py`, with mirrored tests.
- Define `contracts/step-request.schema.json` and
  `contracts/step-outcome.schema.json`.
- Tests, all driven by a fake Harness that calls `complete`:
  - full `speckit` run: specify, gate approve, tasks, implement;
  - gate reject aborts;
  - interruption after each pause, then `next` and continuation;
  - failed outcome propagates;
  - stale, duplicate, and mismatched request ids are rejected without changing
    state;
  - outputs are visible to expressions as `steps.<id>.output`.

Exit: the `speckit` workflow completes end to end without any integration.

## Phase 3: Freeze-Boundary Asset Edits

Branch: `feat/core-asset-decoupling`

- Remove the hook blocks and `.specify/extensions.yml` references from the
  eight command templates and the git-extension note from `specify.md`.
- Remove preset and extension layers from `resolve-template` in `common.sh`,
  `common.ps1`, and `scripts/python`, keeping overrides and Core layers.
- Remove integration fields from `workflows/speckit/workflow.yml` and bump its
  version.
- Point the `setup-tasks` recovery hints (Bash, PowerShell, Python) at
  `speckit-init` instead of `specify init`, without changing exit codes.
- Tests:
  - instruction text equals the Phase 0 frozen snapshot;
  - `resolve_template` Python parity tests pass with the reduced layers,
    including a negative case that preset and extension directories are
    ignored;
  - Windows PowerShell 5.1 evidence for the PowerShell script changes.
- Delete `tests/test_command_template_hooks.py` and
  `tests/test_registered_command_hook.py`.

Exit: Core assets no longer reference removed subsystems.

## Phase 4: Remove Community Distribution

Branch: `feat/remove-community-distribution` (split into reviewable PRs if
needed)

Remove, together with their tests, docs, and packaging entries:

- the repository-root `extensions/`, `presets/`, and `bundles/` asset
  directories and catalogs, and `workflows/catalog*.json` and
  `workflows/step-catalog*.json`;
- `src/specify_cli/{extensions,presets,bundles,artifacts,events,authentication,selfs,mcp_server}`,
  `bundler.py`, `catalogs.py`, `command_mcp.py`, `mcp_version.py`,
  `_installed_info_json.py`, `_installed_list_json.py`, and
  `_download_security.py` unless a retained module still needs it;
- self-upgrade logic in `_version.py`, keeping version reporting;
- workflow catalogs, `workflow add/remove/update/search/enable/disable`, the
  `workflow step` command group, step packages, overlays, `slot`, function
  plugins, the `github` and `init` steps, and the `bugfix` and `assess`
  workflows;
- community catalog GitHub Actions workflows and docs (`add-community-*`,
  `catalog-assign.yml`, `extension-version-guard.yml`, `bug-*`,
  `feature-assess`, `pr-assess`), after confirming each has no Core use;
- `pyproject.toml` `force-include` entries for removed assets.

Tests: shrink the import-boundary allowlist; a wheel-build test asserts that
none of the removed packages or assets are present.

Exit: no community distribution code, assets, or catalogs remain.

## Phase 5: Remove Integrations

Branch: `feat/remove-integrations`

- Remove `src/specify_cli/integrations/`, `agents.py`, `integration_runtime.py`,
  `integration_state.py`, `integration_status.py`, `_agent_config.py`,
  `_init_options.py`, `_invocation_style.py`, `command_init.py`, root
  `integrations/` catalogs, and the integration dispatch path in the engine
  and steps.
- Remove the `specify` console script; only `speckit` and `speckit-install`
  remain.
- Simplify `command_check.py` to Core prerequisites.
- Re-home `shared_infra.py` content that Core still uses into
  `src/specify_cli/core/`.
- Delete `tests/integrations/`, `tests/test_agent_config_consistency.py`, and
  other integration-only tests.
- Switch the import-boundary test to strict mode: no allowlist.

Exit: Core imports, packages, and runs the full handoff suite without any
integration code.

## Phase 6: Documentation and Governance

Branch: `docs/core-workflow-only`

- Delete `design/integration.md`, `design/mcp.md`, `design/extension.md`, and
  `design/catalogs.md`; update `workflow-step.md`, `shared.md`, `cli.md`, and
  `file-helper.md`.
- Update `AGENTS.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`,
  `README.md`, and `docs/` (remove integrations, extensions, presets, bundles,
  community, workflow-step catalog pages; rewrite installation and quickstart
  around `uvx --from <source> speckit-install` and `speckit-init`, with no
  `uv tool install` step).
- Update release automation and `CHANGELOG.md`, and bump the major version.

## Phase 7: Acceptance

Run the acceptance criteria in the target document:

- Build the wheel. On a clean environment with only `uv` and `git`, run
  `uvx --from <wheel> speckit-install --dest <tmp> --source <spec>`, then
  `uvx --from <wheel> speckit core install` in a temporary project, and run the
  Phase 2 handoff suite against the installed package. Assert that no Spec Kit
  command was added to `PATH` and that the wheel declares only the `speckit`
  and `speckit-install` console scripts.
- Full validation: `.\.venv\Scripts\python.exe -m pytest tests -q`,
  `uvx ruff@0.15.0 check src tests`, `git diff --check`, and ShellCheck.
- Manual: from a pushed tag, run
  `uvx --from git+https://github.com/bigsmartben/spec-kit@<tag> speckit-install`,
  onboard one real Harness with `speckit-init`, run all eight Skills and one
  full `speckit` workflow, and record the onboarding report as evidence.

## Risks

| Risk | Mitigation |
| --- | --- |
| Harnesses without a shell tool cannot call `workflow complete`. | `speckit-init` validates shell access and reports the Harness as unsupported instead of degrading. |
| Neutral command references read worse than native `/speckit-*` invocations. | `speckit-init` documents the Harness's invocation form in its local guide; Skill text stays neutral. |
| The first `uvx` call for a pinned source needs network access and adds latency. | Pins use a resolved commit so later calls reuse the `uv` cache; `speckit-init` runs `<engine> check` once during onboarding to warm the cache. |
| The global `speckit-init` and a project's engine drift to different versions. | Each project uses only its recorded pinned source; upgrading a project is an explicit `speckit-init` action. |
| `specify-cli` on PyPI belongs to `upstream`, so a bare `uvx --from specify-cli` would run the wrong product. | All documented sources are Git URLs to `bigsmartben/spec-kit`; `speckit-install` refuses an unresolvable source without `--source`. |
| Large deletions hide accidental Core regressions. | Phase 0 snapshots, strict import boundary, and additive-before-removal ordering. |
| Personal fork can no longer merge `upstream`. | Accepted by D6. Cherry-pick upstream fixes into retained Core files when needed. |
