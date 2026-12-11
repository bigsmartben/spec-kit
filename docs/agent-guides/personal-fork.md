# Personal Fork Agent Guide

This guide defines the default downstream workflow for `bigsmartben/spec-kit`.
It applies when an agent is asked to develop, publish, or install a personal
Spec Kit version. It does not authorize unrelated work or replace task-specific
approval requirements.

## Repository Roles

- `origin` must target `bigsmartben/spec-kit`.
- If configured, `upstream` must target `github/spec-kit`.
- Treat `upstream` as read-only unless the user explicitly requests an upstream
  contribution.
- Do not push to, open a pull request against, or post review activity in
  `github/spec-kit` unless that action is explicitly requested for the current
  task.

Before changing repository state, verify `origin` and any configured `upstream`:

```powershell
git remote -v
git remote get-url origin
git remote get-url upstream
```

## Development Workflow

1. Preserve the user's existing commits, staged changes, and working tree.
2. Use a `feat/`, `fix/`, `docs/`, or `chore/` branch in the
   personal fork. Include an issue number when one exists.
3. Read the relevant architecture and testing guidance indexed by `AGENTS.md`
   and `CONTRIBUTING.md` before changing implementation or behavior.
4. Make one focused change, add required positive/negative and regression
   coverage, and run the smallest relevant validation first.
5. Commit only the intended files. Agent-authored commits must include the
   `Assisted-by:` trailer required by `CONTRIBUTING.md`, and tool-generated
   `Co-authored-by:` trailers must be retained.
6. When requested, push the feature branch to `origin`, never `upstream`.
7. For personal work, merge the branch into the personal fork's `main` only
   when the current task explicitly requests that lifecycle and the merge is
   safe. Open a pull request in `bigsmartben/spec-kit` when a review trail is
   useful; do not substitute an upstream pull request.

Do not reset, force-push, replace the personal `main`, or rewrite shared
history. If the local and remote histories have diverged, inspect and preserve
both lines before choosing a merge or a new integration branch.

## Upstream Synchronization

This Core-only fork does not merge `upstream/main`. Inspect individual
upstream fixes, then cherry-pick or port only changes relevant to retained
Core files. Verify the affected behavior before proposing the port.

## Validation

Use this checkout's own environment:

```powershell
uv sync --extra test
.\.venv\Scripts\speckit.exe --help
.\.venv\Scripts\python.exe -m pytest <affected-test-paths> -q
```

Add the required manual workflow evidence for Skill behavior and
Windows PowerShell 5.1 evidence for PowerShell behavior. Do not run tests from
another checkout's editable install.

## Tags and Installation

For reproducible personal installation, prefer a commit SHA:

```powershell
uvx --from "git+https://github.com/bigsmartben/spec-kit@<commit-sha>" speckit-install
```

When explicitly authorized to release, follow the
[release process](../../.github/workflows/RELEASE-PROCESS.md), then bootstrap
from the validated `v<version>` tag:

```powershell
uvx --from "git+https://github.com/bigsmartben/spec-kit@v<version>" speckit-install
```

Invoke `speckit-init` inside the Harness. Project engine calls use the
resolved commit pin. A public fork is not a private artifact store; do not commit
credentials or confidential team data.

## Automation Boundary

This document and `AGENTS.md` guide coding agents. GitHub Actions does not read
or infer execution from them. Automation must be defined explicitly in
`.github/workflows/` only when a repeatable CI, build, or release task needs it.
