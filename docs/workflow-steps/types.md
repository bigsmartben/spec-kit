# Built-in workflow step types

Core has eleven step types. Each step has an `id`; omitting `type` selects
`command`. For YAML layout and invocation, see
[authoring workflows](../workflows/developing.md) and the
[workflow CLI](../workflows/cli.md).

| Type | Main fields | Behavior |
| --- | --- | --- |
| `command` | `command`, `input` | Request a logical operation from the Harness |
| `prompt` | `prompt` | Request free-form work from the Harness |
| `gate` | `message`, `options`, `verdict_input`, `on_reject` | Wait for an operator's decision |
| `shell` | `run`, `env`, `strict`, `timeout`, `output_format` | Run an authored local shell command |
| `if` | `condition`, `then`, `else` | Execute the selected branch |
| `switch` | `expression`, `cases`, `default` | Select a branch by matching the expression's value |
| `while` | `condition`, `steps`, `max_iterations` | Repeat while a condition holds |
| `do-while` | `condition`, `steps`, `max_iterations` | Execute once, then evaluate the condition before repeating |
| `fan-out` | `items`, `step`, `max_concurrency` | Run a template once per item |
| `fan-in` | `wait_for`, `output` | Aggregate the outputs of named steps |
| `workflow` | `workflow`, `input` | Call a project-local workflow in the current run |

## Harness steps

```yaml
- id: tasks
  command: speckit.tasks
  input:
    args: "{{ inputs.spec }}"
- id: audit
  type: prompt
  prompt: "Check each work package against the frozen contract."
```

The engine resolves the inputs and checkpoints a request. It does not launch
an agent process. The Harness reads the request with `workflow next --json`
and submits its result with `workflow complete`. Later steps can reference
the submitted text as `steps.<id>.output.output` and the evidence paths as
`steps.<id>.output.evidence`. There is no integration, model,
or capture configuration; the Harness owns invocation and evidence. Command
and prompt steps cannot appear inside fan-out, even via a child workflow:
there is only one pending Harness request per run.

## Gate steps

Interactive runs can prompt directly. JSON runs never prompt, regardless
of stdin. Without a verdict they pause; an orchestrator should present
the decision to the user and pass it to `workflow resume`.

```yaml
inputs:
  verdict:
    type: string
    enum: ["", approve, reject]
    default: ""
steps:
  - id: review
    type: gate
    message: "Approve the specification?"
    options: [approve, reject]
    verdict_input: verdict
    on_reject: retry
```

Use `workflow resume <run-id> --input verdict=approve --json`. The verdict
must be a declared input. It matches options case-insensitively; invalid or
non-string values fail. `output.choice` preserves the configured option
spelling. The default `on_reject: abort` stops the run. `skip` proceeds and
`retry` pauses again; a retry consumes a bound rejection by resetting that
input to `""`. If it has an enum, include `""`. The canonical `review-spec`
gate aborts on rejection. Verdict-bound gates cannot run inside fan-out.

## Shell step

`shell` launches a local command with the caller's privileges, not inside a
sandbox. Review the workflow, called definitions, files, and environment
before running it. Use `strict: true` to reject expressions in `run`, and
bind dynamic data through `env`:

```yaml
- id: display
  type: shell
  strict: true
  env:
    RESULT: "{{ inputs.summary }}"
  run: 'printf "%s\n" "$RESULT"'
```

The example uses POSIX shell syntax. For a cross-platform command, read the
environment inside the invoked program. The default timeout is 300 seconds.
Shell output records `stdout`, `stderr`, and `exit_code`. `output_format: json`
also parses stdout into `output.data`; invalid JSON fails the step.

### Shell step environment variables

`SPECKIT_WORKFLOW_DIR` is the absolute source directory when available and
cannot be overridden. Environment names are literal identifiers
(`[A-Za-z_][A-Za-z0-9_]*`). Bindings apply only to the subprocess and must
resolve to strings without NUL characters. A single expression preserves
its value type; use `to_json` to encode structured data. Strict mode does
not validate execution-controlling environment variables or commands.
See [interpolation and shell safety](../workflows/expressions.md#interpolation-and-shell-safety).

## Branches, loops, and aggregation

Branch and loop conditions use [expressions](../workflows/expressions.md).
Keep loops bounded with `max_iterations`. Fan-out `items` must resolve to
a list. Each `step` receives its current `item`; `max_concurrency` defaults
to one and results stay in item order. Reference the fan-out step by its
declared `id` in `wait_for`, not by a generated item alias. Its results are
available in `steps.<fan-out-id>.output.results`.

## Workflow composition

A `workflow` step calls `.specify/workflows/<id>/workflow.yml` by its exact
ID:

```yaml
- id: release-notes
  type: workflow
  workflow: draft-notes
  input:
    release: "{{ inputs.release }}"
```

Pass only declared child inputs. The child does not inherit the parent's
inputs, step results, or defaults. Define values that may cross back via the
child's `outputs`, for example `report: {value: "{{ steps.draft.output.data }}"}`.
The parent reads `steps.<call-id>.output.report`; private records and logs
are not returned. Core binds the child definition into the root run so resume
does not require rereading its source. Active call cycles are rejected; the
maximum included depth is 16 with the root at zero.

To supply a verdict for a child gate, map a root-declared input through
each call boundary. Resume the root run; structured status identifies the
gate's scope. `continue_on_error: true` on the call handles a returned child
failure or a call contract error, not an explicit abort, pause, expression
error, or checkpoint failure.
