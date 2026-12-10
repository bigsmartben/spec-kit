---
name: speckit-init
description: "Onboard the current project to Spec Kit Core: install the Core Workflow and Skills with the pinned engine, expose them in this Harness, and verify the workflow handoff protocol."
compatibility: "Requires uv (uvx), git, and the ability to run shell commands in the project."
metadata:
  author: "github-spec-kit"
  source: "skills/speckit-init/SKILL.md"
  pinned-source: "{{PINNED_SOURCE}}"
---

# speckit-init

Onboard the current project to Spec Kit Core inside this Harness. Core owns the
Workflow definition, templates, scripts, and the rendered Skill set. This Skill
only connects them to this Harness; it never edits Core assets by hand.

## Engine

Every Core call in this Skill uses the pinned engine:

```text
ENGINE = uvx --from {{PINNED_SOURCE}} speckit
```

If the project already has `.specify/core.json`, read its `source` field. When
it differs from the pinned source above, tell the user which version each side
uses and ask whether to upgrade the project. Without approval, use the
project's recorded source as `ENGINE` and do not run `core install`.

## Steps

1. **Inspect the Harness.** Identify where this Harness reads project Skills (or
   equivalent instruction files), how it runs shell commands, and its
   permission model. Do not assume a directory; confirm it from the Harness's
   own documentation or configuration.
2. **Inspect the project.** Read existing agent instructions (for example
   `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`) and the
   repository layout. Note anything you must not overwrite.
3. **Check prerequisites.** Confirm shell commands work, then run
   `ENGINE check`. Stop and report if it fails.
4. **Install Core.** Run `ENGINE core install --json` in the project root (add
   `--script ps|sh|py` when the project needs a specific script variant). This
   materializes `.specify/` and the complete Skill set in
   `.specify/skills/speckit-*/SKILL.md`. Never copy or render these files
   yourself. If the result lists preserved or skipped files, show them to the
   user; only re-run with `--force` after explicit approval.
5. **Expose the Skills.** Make every `.specify/skills/speckit-*` directory
   available in this Harness's native project Skill location, by copy or link
   as the Harness supports. Copy the files unchanged; do not re-render or
   rewrite them. Expose all eight Skills, including optional ones.
6. **Write the Harness guide.** Add a short project-local guide for this
   Harness describing the Workflow handoff protocol:
   - start: `ENGINE workflow run speckit --input spec="<feature>" --json`;
   - when the run pauses with a step request (`kind: command`), run the Skill
     named in `skill` with `args`; for `kind: prompt`, act on `prompt`;
   - report the outcome:
     `ENGINE workflow complete <run_id> --request <request_id> --status completed|failed [--output-file <file>] [--evidence <path>]...`;
   - when the run pauses at a gate, show the gate message to the user and pass
     only the user's decision with
     `ENGINE workflow resume <run_id> --input <verdict_input>=<option>`;
   - after an interruption, run `ENGINE workflow next <run_id> --json` to get
     the current pending request or gate.
   Use the project's pinned source in every command.
7. **Map operations to Skills.** Generate only the local mapping this Harness
   needs between Core operation names (`speckit.<name>`) and the exposed
   `speckit-<name>` Skills. Core never reads this mapping.
8. **Keep Harness details local.** Store the guide, mapping, and any launch
   details inside the project, in the Harness's own configuration area. Do not
   create a Spec Kit integration registry.
9. **Do not overwrite unrelated configuration.** Merge into existing
   instruction files only with clearly delimited sections; leave other content
   untouched.
10. **Preserve customizations.** If an exposed Skill or guide already exists
    and differs, ask the user before replacing it.
11. **Validate.** Confirm that each of the eight Skills is visible to the
    Harness, `ENGINE workflow info speckit` loads the workflow, and
    `ENGINE core status --json` reports no missing files. Then validate gate
    behavior, checkpoint/resume, and one handoff round trip through
    `ENGINE workflow complete` on a throwaway run, and report the run id.
12. **Report.** Summarize the installed Core version and pinned source, where
    the Skills were exposed, files created or changed, anything preserved or
    skipped, validation results, and how to remove the onboarding
    (`ENGINE core uninstall`, plus deleting the exposed Skills, guide, and
    mapping you created).
