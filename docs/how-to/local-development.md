# Develop Spec Kit locally

Use the checkout's own environment:

```bash
uv sync --extra test
uv run speckit --help
uv run pytest tests
```

On Windows, use `.\.venv\Scripts\python.exe -m pytest tests -q` to target
the same environment. Do not install a global CLI to develop Core.
For validation from the built wheel, set `SPECKIT_TEST_WHEEL=1` and run
`uv run pytest tests/contract/test_core_wheel.py -q`.
See [CONTRIBUTING.md](../../CONTRIBUTING.md) for evidence requirements.
