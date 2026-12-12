# Core workflows

The bundled `speckit` workflow runs **Specify → review-spec → Tasks →
Implement**. The engine owns step order, expressions, gates, and checkpoints.
The Harness executes command and prompt requests and reports results through
the [handoff protocol](cli.md).

Run a project definition either by ID (read from
`.specify/workflows/<id>/workflow.yml`) or by a YAML file path.
See [authoring](developing.md) for the local schema. A run records the
definition it started with; later changes to YAML do not rewrite it.
