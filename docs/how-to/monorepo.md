# Use Core in a monorepo

Run `speckit-init` separately in each member project that uses Core. Each
member keeps its own `.specify/` directory, constitution, and engine pin.
The Harness must expose the Skills in the scope that matches the member.

To run workflow commands or scripts from elsewhere, set `SPECIFY_INIT_DIR`
to the member directory containing `.specify/`:

```bash
SPECIFY_INIT_DIR=apps/web uvx --from '<web-project-pin>' speckit workflow list
```

On PowerShell, set `$env:SPECIFY_INIT_DIR = 'apps/web'` before the command
and clear it afterward. The override is resolved from the working directory.
If it is invalid, project workflow commands fail rather than silently
targeting the repository root. For `core install`, `core status`, and
`core uninstall`, use the explicit directory argument.
