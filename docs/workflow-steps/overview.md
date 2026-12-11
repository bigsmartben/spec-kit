# Workflow steps

Core has a fixed set of [built-in step types](types.md). A local workflow
selects steps by `type`, with `command` as the default. Command and prompt
steps hand off work to the Harness; deterministic steps execute in Core.
