"""Resolve the pinned package source used to invoke the Core engine.

The engine is invoked as ``uvx --from <pinned source> speckit``. The pinned
source is derived from the installed distribution's PEP 610
``direct_url.json``: a Git URL plus its resolved commit, or a remote archive
URL. Anything else (a local wheel, a local directory, or a registry install)
cannot be reproduced on another machine and must be passed explicitly.
"""

from __future__ import annotations

import importlib.metadata
import json
import re
from typing import Any

DISTRIBUTION = "specify-cli"

_COMMIT_RE = re.compile(r"^[0-9a-f]{7,64}$")


class SourceResolutionError(ValueError):
    """Raised when no reproducible pinned source is available."""


def source_from_direct_url(data: Any) -> str | None:
    """Return a pinned ``uvx --from`` source for a PEP 610 record, or None."""
    if not isinstance(data, dict):
        return None
    url = data.get("url")
    if not isinstance(url, str) or not url:
        return None
    vcs_info = data.get("vcs_info")
    if isinstance(vcs_info, dict):
        if vcs_info.get("vcs") != "git":
            return None
        commit = vcs_info.get("commit_id")
        if not isinstance(commit, str) or not _COMMIT_RE.match(commit):
            return None
        base = url if url.startswith("git+") else f"git+{url}"
        return f"{base}@{commit}"
    archive_info = data.get("archive_info")
    if isinstance(archive_info, dict) and url.startswith(("https://", "http://")):
        return url
    return None


def read_direct_url(distribution: str = DISTRIBUTION) -> Any:
    """Return the parsed ``direct_url.json`` of *distribution*, or None."""
    try:
        dist = importlib.metadata.distribution(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None
    raw = dist.read_text("direct_url.json")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def validate_source(source: str) -> str:
    """Validate an explicit ``--source`` value and return it stripped."""
    value = source.strip()
    if not value:
        raise SourceResolutionError("Source must not be empty.")
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        raise SourceResolutionError(f"Source must not contain whitespace: {source!r}")
    if value.startswith("-"):
        raise SourceResolutionError(f"Source must not start with '-': {source!r}")
    return value


def resolve_pinned_source(explicit: str | None = None) -> str:
    """Return the pinned source, preferring an explicit value.

    Raises ``SourceResolutionError`` when neither an explicit source nor a
    reproducible PEP 610 record is available.
    """
    if explicit is not None:
        return validate_source(explicit)
    resolved = source_from_direct_url(read_direct_url())
    if resolved is None:
        raise SourceResolutionError(
            "Cannot resolve a reproducible package source for this installation. "
            "Pass --source with a Git URL such as "
            "'git+https://github.com/bigsmartben/spec-kit@<commit or tag>'."
        )
    return resolved


def engine_command(source: str) -> str:
    """Return the engine invocation for *source*."""
    return f"uvx --from {source} speckit"
