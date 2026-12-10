"""Tests for pinned engine source resolution."""

from __future__ import annotations

import pytest

from specify_cli.core import source as source_module
from specify_cli.core.source import (
    SourceResolutionError,
    engine_command,
    resolve_pinned_source,
    source_from_direct_url,
    validate_source,
)

COMMIT = "0123456789abcdef0123456789abcdef01234567"


def test_git_install_pins_resolved_commit() -> None:
    data = {
        "url": "https://github.com/bigsmartben/spec-kit",
        "vcs_info": {"vcs": "git", "commit_id": COMMIT, "requested_revision": "v2.0.0"},
    }

    assert source_from_direct_url(data) == f"git+https://github.com/bigsmartben/spec-kit@{COMMIT}"


def test_remote_archive_is_used_as_is() -> None:
    url = "https://example.com/spec-kit-2.0.0.tar.gz"

    assert source_from_direct_url({"url": url, "archive_info": {}}) == url


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"url": "file:///C:/src/spec-kit", "dir_info": {"editable": True}},
        {"url": "file:///tmp/spec_kit-2.0.0-py3-none-any.whl", "archive_info": {}},
        {"url": "https://github.com/x/y", "vcs_info": {"vcs": "hg", "commit_id": COMMIT}},
        {"url": "https://github.com/x/y", "vcs_info": {"vcs": "git", "commit_id": "main"}},
    ],
)
def test_unreproducible_sources_resolve_to_none(data: object) -> None:
    assert source_from_direct_url(data) is None


def test_resolve_prefers_explicit_source(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(source_module, "read_direct_url", lambda: pytest.fail("not consulted"))

    assert resolve_pinned_source(" git+https://h/r@v1 ") == "git+https://h/r@v1"


def test_resolve_uses_direct_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        source_module,
        "read_direct_url",
        lambda: {"url": "https://h/r", "vcs_info": {"vcs": "git", "commit_id": COMMIT}},
    )

    assert resolve_pinned_source() == f"git+https://h/r@{COMMIT}"


def test_resolve_fails_with_source_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(source_module, "read_direct_url", lambda: None)

    with pytest.raises(SourceResolutionError, match="--source"):
        resolve_pinned_source()


@pytest.mark.parametrize("value", ["", "   ", "--from x", "a b", "a\tb"])
def test_invalid_explicit_sources_are_rejected(value: str) -> None:
    with pytest.raises(SourceResolutionError):
        validate_source(value)


def test_engine_command() -> None:
    assert engine_command("git+https://h/r@abc") == "uvx --from git+https://h/r@abc speckit"
