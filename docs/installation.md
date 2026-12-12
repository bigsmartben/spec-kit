# Install Spec Kit Core

Use a Harness that can expose project Skills and run shell commands, plus
Git and [uv](https://docs.astral.sh/uv/). See the
[supported operating systems](../SUPPORT.md#operating-system-support) and use
PowerShell 7 (`pwsh`) if you select the PowerShell script variant. Choose a
tested SHA or tag from `bigsmartben/spec-kit` in the command below. The
unqualified PyPI package belongs to a different repository.

```bash
uvx --from 'git+https://github.com/bigsmartben/spec-kit@<commit-or-tag>' speckit-install
```

The installer writes `speckit-init/SKILL.md` to `~/.agents/skills/`. Supply
`--dest <directory>` to choose the global Skills location for your Harness.
Only this Skill is installed globally. The installer embeds the Git URL and
resolved commit so project commands remain tied to the intended engine.

Open the target project in the Harness and run `speckit-init`. The Skill
checks prerequisites, installs Core, exposes the eight project Skills, and
records a short Harness-local guide. Review any onboarding file conflicts
before approving replacements.

The project stores its pin in `.specify/core.json`. Invoke the engine as
`uvx --from <pinned-source> speckit`, substituting that recorded source.
`speckit check --script ps|sh|py` checks the tools for the selected script
variant; absent a selection, Windows uses `ps` and other hosts use `sh`.
The first invocation may download a cached environment; nothing is installed
on `PATH`.
