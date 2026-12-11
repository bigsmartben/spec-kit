# Core assets

Core includes eight rendered Skills under `.specify/skills/`, templates under
`.specify/templates/`, one selected script variant under `.specify/scripts/`,
and the canonical `.specify/workflows/speckit/workflow.yml`. Projects can
provide template overrides under `.specify/templates/overrides/`. No other
template layers are used.

The installer tracks managed files by hash; use `core status --json` to
inspect modified or missing files. Install and uninstall preserve modified
files by default. The Harness owns its own copies or links, onboarding guide,
and permissions; Core does not manage them.
