# AGENTS.md

Spec Kit Core ships eight SDD Skills, project assets, and a resumable
workflow engine. The Harness owns Skill invocation, permissions, and human
interaction. Read [the Core design](design/core-workflow-only.md) before
changing this boundary or the frozen Specify, Task, and Implement roles.

- CLI commands: read [shared architecture](design/shared.md) and
  [CLI architecture](design/cli.md). Keep commands in `command_<name>.py`,
  test them at their mirrored paths, and keep domain behavior below Typer.
- Workflow changes: read [workflow step design](design/workflow-step.md).
  Keep the built-in registry explicit and the Harness handoff durable.
- Managed files: follow [FileHelper](design/file-helper.md). Separate trusted
  project, source, and destination roots.
- Deterministic behavior: follow [CONTRIBUTING.md](CONTRIBUTING.md#testing-deterministic-behavior)
  for positive, negative, and before/after regression evidence. Test in
  this checkout's own `.venv`, not another editable install.
- All distributed PowerShell scripts target Windows PowerShell 5.1.
  Use compatible cmdlets, .NET APIs, and encodings; preserve Bash/Python
  parity and provide 5.1 evidence for behavior changes.
- Branches, releases, and upstream changes: follow the
  [personal fork guide](docs/agent-guides/personal-fork.md) and the
  [agent-authorship rules](CONTRIBUTING.md#agent-authored-git-and-review-activity).
