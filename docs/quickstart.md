# Run the Core workflow

[Install the global Skill](installation.md), then invoke `speckit-init` in
your project's Harness. You can start with `speckit-constitution` to record
project principles. Ask the Harness to start the `speckit` workflow with
your feature description.

The Harness starts the engine using the `source` value in
`.specify/core.json`:

```bash
uvx --from '<pinned-source>' speckit workflow run speckit --input 'spec=Add a keyboard shortcut to save drafts' --json
```

The first request names `speckit-specify`. After the Harness completes that
request, review `spec.md`, `prototype.html`, and the UAT scenarios in
`quickstart.md`. Approve or reject the review; only your decision should be
passed to the gate. The next requests are `speckit-tasks` and
`speckit-implement`. Tasks must cover the frozen contract; implementation
records the actual build and UAT evidence.

If interrupted, use `workflow next <run-id> --json` with the same pin.
The [CLI reference](workflows/cli.md) shows how the Harness reports each result
and resumes a gate. The Skills can also be invoked individually using the
syntax recorded by `speckit-init`.
