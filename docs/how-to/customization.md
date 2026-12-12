# Adapt Core to your project

Record project-wide constraints in the constitution and describe the
observable contract in the specification. To customize an artifact template,
copy its Core version to `.specify/templates/overrides/` using the same
file name. The runtime resolves this project override before the Core
template. Keep artifact fields needed by downstream Skills and UAT.

Use [local workflow YAML](../workflows/developing.md) for a different workflow.
Do not modify the canonical `speckit` definition to change the frozen
phase responsibilities. The Harness guide and local Skill mappings can use
the Harness's own paths without changing any Core asset.
