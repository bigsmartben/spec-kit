# Contributing to Spec Kit

Hi there! We're thrilled that you'd like to contribute to Spec Kit. Contributions to this project are [released](https://help.github.com/articles/github-terms-of-service/#6-contributions-under-repository-license) to the public under the [project's open source license](LICENSE).

Please note that this project is released with a [Contributor Code of Conduct](CODE_OF_CONDUCT.md). By participating in this project you agree to abide by its terms.

## Prerequisites for running and testing code

These are one time installations required to be able to test your changes locally as part of the pull request (PR) submission process.

1. Install [Python 3.11+](https://www.python.org/downloads/)
1. Install [uv](https://docs.astral.sh/uv/) for package management
1. Install [Git](https://git-scm.com/downloads)
1. For manual Skill tests, use a Harness that supports [Core onboarding](docs/installation.md).

<details>
<summary><b>💡 Hint if you are using <code>VSCode</code> or <code>GitHub Codespaces</code> as your IDE</b></summary>

<br>

Provided you have [Docker](https://docker.com) installed on your machine, you can leverage [Dev Containers](https://containers.dev) through this [VSCode extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers), to easily set up your development environment, with aforementioned tools already installed and configured, thanks to the `.devcontainer/devcontainer.json` file (located at the root of the project).

To do so, simply:

- Checkout the repo
- Open it with VSCode
- Open the [Command Palette](https://code.visualstudio.com/docs/getstarted/userinterface#_command-palette) and select "Dev Containers: Open Folder in Container..."

On [GitHub Codespaces](https://github.com/features/codespaces) it's even simpler, as it leverages the `.devcontainer/devcontainer.json` automatically upon opening the codespace.

</details>

## Submitting a pull request

> [!NOTE]
> If your pull request introduces a large change that materially impacts the work of the CLI or the rest of the repository (e.g., you're introducing new templates, arguments, or otherwise major changes), make sure that it was **discussed and agreed upon** by the project maintainers. Pull requests with large changes that did not have a prior conversation and agreement will be closed.

1. Fork and clone the repository
1. Set up this checkout's `.venv` using the [local development guide](docs/how-to/local-development.md)
1. Make sure the CLI works: `.venv/bin/speckit --help` (Windows PowerShell: `.\.venv\Scripts\speckit.exe --help`)
1. Create a new branch (see [Branch naming](#branch-naming) below)
1. Make your change, add tests, and make sure everything still works
1. Test the CLI functionality with a sample project if relevant
1. Push to your fork and submit a pull request
1. Wait for your pull request to be reviewed and merged.

Use a separate `.venv` per checkout or worktree and run the CLI and tests through
that environment's explicit executable paths. Follow [Testing setup](#testing-setup)
before running manual Skill tests.

Here are a few things you can do that will increase the likelihood of your pull request being accepted:

- Follow the project's coding conventions.
- Write tests for new functionality.
- Update documentation (`README.md`, `spec-driven.md`) if your changes affect user-facing features.
- Keep your change as focused as possible. If there are multiple changes you would like to make that are not dependent upon each other, consider submitting them as separate pull requests.
- Write a [good commit message](http://tbaggery.com/2008/04/19/a-note-about-git-commit-messages.html).
- Test your changes with the Spec-Driven Development workflow to ensure compatibility.

Accounts with three open pull requests may continue submitting changes, but additional submissions may be placed behind contributions from other authors in the review queue. Coding agents must follow the [agent-authored PR rules](#agent-authored-git-and-review-activity) before opening another pull request.

The [Core design](design/core-workflow-only.md) defines scope. Do not add
community distribution or Harness-specific adapters. Changes to the Harness
protocol must keep schemas, CLI behavior, and cross-process tests aligned.

### Evidence gate

A contribution is evaluated on the evidence it carries, not on how plausible its reasoning sounds. The same bar applies to everyone — human and AI-assisted contributions are judged identically.

A valid, in-scope change that arrives without evidence is not rejected outright. It may be labeled [`triage-can-wait`](#triage-and-author-labels) and held behind proven work until evidence is added, at which point it can be reprioritized.

What counts as evidence:

- **A reproduction or a linked real-world report** — a failing case, a stack trace, or a link to an issue where the problem actually occurred. "This could theoretically fail" reasoning on its own does not clear the gate.
- **A regression test that fails on `main` and passes with your change** — this proves both that the problem is real and that your change fixes it.
- **Scope discipline** — one concern per pull request. Split unrelated changes into separate PRs (see the [focused-change guidance](#submitting-a-pull-request) above); sprawling batch diffs are hard to review and slow to land.
- **Disclosed AI assistance** — if any AI tooling was involved, disclose it and its extent per [AI contributions in Spec Kit](#ai-contributions-in-spec-kit).

Speculative hardening is welcome, but it sits behind proven, evidence-backed work. If you can attach a reproduction and a failing test, your change moves to the front; if you can't yet, say so, and it will be queued rather than closed.

### Review rubric

Triaged items are weighed across seven dimensions, each scored `0`–`2` (`0` absent, `1` partial, `2` clearly demonstrated), for a maximum of 14. The score guides **prioritization** — it is not a hard pass/fail gate. The one firm rule is the [evidence gate](#evidence-gate) above: theoretical-only changes with no evidence are deprioritized.

| Dimension | What it measures |
|---|---|
| D1 — Real-world evidence | A reproduction or linked report, versus theory alone |
| D2 — Reachability / severity | Whether the issue can actually be hit, and how bad it is |
| D3 — Scope discipline | One focused concern per PR, no unrelated changes |
| D4 — Test evidence | A regression test that fails on `main` and passes with the change |
| D5 — Disclosure / understanding | AI use disclosed, and the author understands the change |
| D6 — Cost vs. benefit | Value delivered against added complexity and maintenance cost |
| D7 — Roadmap alignment | Fit with Spec Kit's goals and direction |

### Triage and author labels

Every triaged item receives one **verdict** label recording where it stands. **Author** labels signal the specific action needed to move an item forward.

Verdict (one per item):

| Label | Meaning |
|---|---|
| `triage-must-have` | Verdict: high-value, important work for Spec Kit — do first |
| `triage-nice-to-have` | Verdict: evidence-backed fix or greenlit feature — land after review |
| `triage-can-wait` | Verdict: valid and in-scope but deprioritized; held behind the evidence gate |
| `triage-out-of-scope` | Verdict: won't land in Core — invalid, duplicate, or outside the Core scope |

Author actions:

| Label | Meaning |
|---|---|
| `author-needs-proof` | The problem isn't demonstrated yet — supply a reproduction or a test that fails on `main` and passes with the change |
| `author-needs-tests` | Real change but missing a regression test — add one that fails before / passes after |
| `author-needs-rescope` | Sprawling or batched diff — split into one focused, single-concern PR |
| `author-needs-disclosure` | AI assistance not disclosed — disclose AI use per CONTRIBUTING |
| `author-needs-info` | Missing detail needed to assess — supply requested info |
| `author-needs-rebase` | Branch conflicts with `main` — rebase and resolve before it can be merged |
| `author-over-cap` | Over the 3-open-PR cap or repetitive batch submissions — please consolidate |
| `author-awaiting` | Waiting on author response (handed off to the existing stale workflow) |

Some pull requests are closed as `triage-out-of-scope` rather than merged, for
example when an existing feature already covers the request or the change belongs
in a Harness rather than Core. A close includes an explanation.

For further reading on the thinking behind this gate, see [one maintainer's perspective on AI-sourced contributions](https://blog.manorrock.com/blog/2026/09/08/spec_kit_ai_source.html). That piece is a personal viewpoint, not project policy — the policy is what's documented here.

### Branch naming

When an issue exists, name the branch `<type>/<issue-number>-<short-slug>`.
For PR-only changes without an issue, use `<type>/<short-slug>` instead.
Choose the prefix from:

| Prefix | When to use | Example |
|---|---|---|
| `feat/` | New features | `feat/2342-workflow-cli-alignment` |
| `fix/` | Bug fixes | `fix/2653-paths-only-validation` |
| `docs/` | Documentation changes | `docs/2677-branch-naming-convention` |
| `chore/` | Maintenance, tooling, CI | `chore/2366-editorconfig` |

Put an existing issue number immediately after the prefix to make the branch
traceable; do not add a PR number later for PR-only changes. Keep the slug
short, descriptive, and kebab-case.

## Development workflow

### Does Spec Kit use Spec Kit?

Test substantial workflow changes through the Core Skills in a separate
scratch project. Small fixes can use the normal issue, pull request, review,
and test process. Keep generated local Harness configuration, `.specify/`,
and scratch `specs/` out of repository history.

### Workflow expectations

When working on spec-kit:

1. Test affected Skills and project templates through the Harness.
2. Check the scoped Bash, Windows PowerShell 5.1, and Python script paths.
3. Keep `specify → review-spec → tasks → implement` and the frozen artifact
   boundaries intact.

### Testing deterministic behavior

Behavioral changes to repository-maintained code or configuration that runs or
controls execution without an LLM require tests for both intended behavior
(positive cases) and relevant invalid inputs, failures, or prevented behavior
(negative cases). This includes Python, shell, and PowerShell code in the CLI,
Core scripts and tooling; workflow step types; and
execution wiring such as script selection, workflow shell steps, and CI `run:`
steps. Existing tests count when they cover the changed behavior.

Behavioral changes to repository-maintained or generated PowerShell
functionality must include evidence from Windows PowerShell 5.1 or reproducible
evidence that demonstrates 5.1 compatibility. All PowerShell scripts in the
repository and all generated PowerShell functionality MUST target Windows
PowerShell 5.1. Check syntax, cmdlet and parameter availability, .NET Framework
APIs, encoding, and process/runtime behavior against that target.

Bug fixes also need a regression test that fails before the fix and passes
afterward. If a baseline or an execution path cannot be tested automatically,
explain the limitation and provide reproducible evidence for the affected
success and failure paths. Prompt-only and other non-behavioral edits do not
require invented tests.

### Recommended validation flow

For the smoothest review experience, validate changes in this order:

1. **Run focused automated checks first** — use the quick verification commands [below](#automated-checks) to catch scaffolding and configuration regressions early.
2. **Run manual workflow tests second** — if your change affects Skills or the
   workflow, follow [manual testing](#manual-testing) and record the results.

### Automated checks

#### Wheel contents and Harness handoff

```bash
SPECKIT_TEST_WHEEL=1 .venv/bin/python -m pytest tests/contract/test_core_wheel.py -q
```

On Windows PowerShell, set `$env:SPECKIT_TEST_WHEEL = '1'` and use
`.\.venv\Scripts\python.exe`. Run this when changing packaging, Core
installation, or the workflow handoff. It does not replace real Harness UAT.

#### Running the full test suite

Complete the [local environment setup](docs/how-to/local-development.md),
then run `pytest` through this checkout's interpreter:

```bash
.venv/bin/python -m pytest tests -q
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

On macOS, use `LC_ALL=en_US.UTF-8 .venv/bin/python -m pytest tests -q`
so Bash Unicode handling uses a UTF-8 locale.

Explicit environment paths prevent tests from importing another checkout's
editable install. Start with the affected test files; run the full suite when
the change requires broader regression coverage.

See [Python version support](SUPPORT.md#python-version-support) for the routine
and full scheduled/manual CI matrices, compatibility policy, and minimum-version
lifecycle.

#### Security checks

```bash
uvx --from pip-audit==2.10.0 pip-audit --disable-pip --require-hashes -r .github/security-audit-requirements.txt --progress-spinner off
```

This command audits the committed hashed requirements snapshot. Pull request,
push, and manual CI runs use the same snapshot so their results stay
deterministic. If dependency metadata changes, refresh and commit the snapshot
before auditing it:

```bash
uv pip compile pyproject.toml --extra test --universal --upgrade --generate-hashes --quiet --no-header --output-file .github/security-audit-requirements.txt
```

The scheduled CI audit resolves the runtime and `test` extra dependency set
across the supported Python and OS matrix to catch newly published advisories.
Upstream package releases drift over time, so even an unrelated PR touching
`pyproject.toml` can fail the `Lint & dependency audit` check until the committed file
is regenerated with the command above and re-committed.

The `lint.yml` workflow runs Ruff, documentation lint, shell checks, and the
committed dependency audit in one job with shared checkout and tool setup.
Independent checks still run after another check fails, and any failure fails
the job. The scheduled dependency-audit matrix runs separately.

#### Shell scripts

```bash
git ls-files -z -- '*.sh' | xargs -0 shellcheck --severity=error
```

The CI `lint.yml` ShellCheck step currently reports and blocks only
error-severity findings. Warnings such as SC2155 are intentionally outside this
check until a follow-up cleanup tightens the threshold.

### Manual testing

#### Testing setup

Build and test the current checkout's wheel first. For end-to-end onboarding
use [the install guide](docs/installation.md) in a separate project, with a
Git source pinned to the revision under test. `speckit-init` discovers the
Harness's local paths; do not substitute another checkout's editable install.

#### Manual testing process

Run each affected Skill in the Harness and verify the files it owns. For the
canonical workflow, start with Specify, record a human review verdict, then
run Tasks and Implement. Verify evidence without changing the frozen contract.

#### Reporting results

Paste this into your PR:

```markdown
## Manual test results

**Harness**: [...] | **OS/Shell**: [...] | **Source pin**: [...]

| Skill or workflow | Result and evidence |
|----------------|-------|
| `speckit-specify` | |
```

#### Determining which tests to run

| Surface | Relevant tests |
| --- | --- |
| Command or artifact templates | Render and run each Skill that owns or consumes them, including prerequisites |
| Bash, PowerShell, or Python scripts | Test affected runtime variants and every direct or transitive Skill caller |
| Installer, renderer, packaging | Check the built wheel and run `speckit-init` in a clean project |
| Workflow engine or handoff | Test affected commands, pauses and resumes, and the full `speckit` workflow |

## AI contributions in Spec Kit

> [!IMPORTANT]
>
> If you are using **any kind of AI assistance** to contribute to Spec Kit,
> it must be disclosed in the pull request or issue.

We welcome and encourage the use of AI tools to help improve Spec Kit! Many valuable contributions have been enhanced with AI assistance for code generation, issue detection, and feature definition.

That being said, if you are using any kind of AI assistance (e.g., agents, ChatGPT) while contributing to Spec Kit,
**this must be disclosed in the pull request or issue**. When AI assistance was used, the disclosure must name:

- **The agent/tool** — e.g., GitHub Copilot, Claude Code, ChatGPT.
- **The model(s)** — e.g., Claude Opus 4.x, GPT-5.
- **The settings/mode** — e.g., reasoning effort, and whether it ran autonomously or under human supervision.
- **The extent** — e.g., documentation comments vs. code generation.

If your PR responses or comments are being generated by an AI, disclose that as well, naming the same agent, model(s), settings/mode, and extent.

As an exception, trivial spacing or typo fixes don't need to be disclosed, so
long as the changes are limited to small parts of the code or short phrases.
The trivial-fix exception does not waive the disclosures below for agents acting
on behalf of a contributor.

An example disclosure:

> Implemented with GitHub Copilot using Claude Opus 4.x in agent/autonomous mode; code generation.

Or a more detailed disclosure:

> I consulted ChatGPT (GPT-5, default settings, human-supervised) to understand the codebase, but the solution
> was fully authored manually by myself.

Failure to disclose this is first and foremost rude to the human operators on the other end of the pull request.

To be clear, this disclosure does not change the level of scrutiny a contribution receives — the same evidence bar applies to
everyone, human and AI-assisted alike. It simply gives maintainers visibility into which models and settings are being used and to
what extent, which in turn helps us judge whether our [`AGENTS.md`](./AGENTS.md) guidance needs refinement over time.

In a perfect world, AI assistance would produce equal or higher quality work than any human. That isn't the world we live in today, and in most cases
where human supervision or expertise is not in the loop, it's generating code that cannot be reasonably maintained or evolved.

### Agent-authored Git and review activity

For an agent acting on behalf of a contributor, disclosure is continuous: the
PR body, each agent-authored commit, and each AI-generated PR comment or reply
must independently identify the agent's involvement. A PR-body disclosure does
not cover later commits or review rounds.

- **Before opening a PR:** Check whether the filing account already has three
  open PRs in this repository. If so, explain that another submission may
  receive lower review priority and obtain the filer's explicit permission.
  Without it, including during autonomous operation, leave the work on a branch
  and report that confirmation is required.
- **For every agent-authored commit:** Include an `Assisted-by:` trailer naming
  the actual agent and model and whether it acted `autonomous` or `supervised`,
  for example, `Assisted-by: GitHub Copilot (model: Claude Opus 4.8, autonomous)`.
  Use `model: unknown` only if the model genuinely cannot be determined. Use
  `supervised` only if a human authored or line-by-line reviewed the change
  before commit. Do not hide agent authorship behind the operator's git
  identity or remove tool-generated `Co-authored-by:` trailers.
- **For each AI-generated PR comment:** Identify the contributor on whose
  behalf it is posted, the agent, model, settings/mode, and extent of AI
  involvement. Restate this in every review-round summary, not just the PR
  body. Post one top-level summary per round with the changes and commit SHA;
  reply inline only for disagreement, deferral, or a non-obvious fix, and keep
  those replies brief. Do not resolve conversations on a reviewer's behalf.
  Avoid emoji, celebratory framing, checklist mirroring, and restating the
  reviewer's comments. Re-request review once, after all feedback is addressed.

Fast responses do not replace disclosure: do not post an unexplained "Done" or
push an undisclosed fix moments after review. Do not claim personal human review
or testing for an automated change; describe the automation truthfully.

### What we're looking for

When submitting AI-assisted contributions, please ensure they include:

- **Clear disclosure of AI use** - You are transparent about AI use, naming the agent/tool, model(s), settings/mode, and the degree to which you're using it for the contribution
- **Human understanding and testing** - You've personally tested the changes and understand what they do
- **Clear rationale** - You can explain why the change is needed and how it fits within Spec Kit's goals
- **Concrete evidence** - Include test cases, scenarios, or examples that demonstrate the improvement
- **Your own analysis** - Share your thoughts on the end-to-end developer experience

### What we'll close

We reserve the right to close contributions that appear to be:

- Untested changes submitted without verification
- Generic suggestions that don't address specific Spec Kit needs
- Bulk submissions that show no human review or understanding

### Guidelines for success

The key is demonstrating that you understand and have validated your proposed changes. If a maintainer can easily tell that a contribution was generated entirely by AI without human input or testing, it likely needs more work before submission.

Contributors who consistently submit low-effort AI-generated changes may be restricted from further contributions at the maintainers' discretion.

Please be respectful to maintainers and disclose AI assistance.

## Resources

- [Spec-Driven Development Methodology](./spec-driven.md)
- [How to Contribute to Open Source](https://opensource.guide/how-to-contribute/)
- [Using Pull Requests](https://help.github.com/articles/about-pull-requests/)
- [GitHub Help](https://help.github.com)
