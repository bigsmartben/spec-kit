# Core release process

Release only from `bigsmartben/spec-kit` after validating the intended
revision. The manually dispatched `Release Trigger` uses the `pyproject.toml`
version by default (without `.devN`). It opens a version-bump PR and pushes
the release tag. This workflow requires the fork's configured `RELEASE_PAT`.
Do not dispatch it for unapproved local work.

The tag workflow builds a wheel, verifies its Core contents and Harness
handoff, and attaches it to the GitHub release. It does not publish to PyPI.
Install from the tested Git tag:

```bash
uvx --from 'git+https://github.com/bigsmartben/spec-kit@<tag>' speckit-install
```

In a real Harness, invoke `speckit-init`, verify all eight Skills, and run
the canonical workflow through review and implementation. Record the tag,
resolved pin, run ID, and any skipped or failed checks in the release evidence.
