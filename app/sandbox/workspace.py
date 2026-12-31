"""
Applies `FileDiff` objects (produced by editor nodes — LLM output) onto
a target workspace directory on disk.

Security note: `FileDiff.path` originates from an LLM, which means it
must be treated as untrusted input. Without validation, a diff path
like `"../../../etc/cron.d/evil"` or an absolute path would let a
compromised or simply-confused editor write outside the intended
workspace. `_resolve_safe_path` is the one function in this whole
project that exists purely for that reason — every call site in this
module MUST go through it rather than `os.path.join` directly.
"""

from __future__ import annotations

import os

from app.graph.state import FileDiff
from app.vcs.paths import publishable_path_problem


class UnsafeDiffPathError(ValueError):
    """Raised when a FileDiff's path would write outside the workspace root."""


def _resolve_safe_path(workspace_root: str, relative_path: str) -> str:
    problem = publishable_path_problem(relative_path)
    if problem:
        raise UnsafeDiffPathError(f"Rejected {relative_path!r}: {problem}")
    candidate = os.path.realpath(workspace_root)
    for component in relative_path.split("/"):
        candidate = os.path.join(candidate, component)
        if os.path.islink(candidate):
            raise UnsafeDiffPathError(f"Refusing to follow a symlink in {relative_path!r}")
    return candidate


def remove_paths(workspace_root: str, paths: list[str]) -> list[str]:
    """
    Deletes files a superseded attempt left behind. Same safety posture as
    `apply_diffs`: every path goes through `_resolve_safe_path` first, and a
    single unsafe path raises before anything is deleted. Missing files are
    fine, and directories are never removed (only regular files).
    """
    resolved = [(p, _resolve_safe_path(workspace_root, p)) for p in paths]
    removed: list[str] = []
    for rel, full in resolved:
        if os.path.isfile(full) or os.path.islink(full):
            os.remove(full)
            removed.append(rel)
    return removed


def apply_diffs(workspace_root: str, diffs: list[FileDiff]) -> list[str]:
    """
    Writes each diff's content to workspace_root/<diff.path>, creating
    parent directories as needed. Returns the list of relative paths
    actually written, in order. Raises `UnsafeDiffPathError` (and
    writes NOTHING, including diffs before the offending one — see
    below) if any diff path is unsafe.

    All-or-nothing behavior: paths are validated in a first pass before
    any file is written, so a single bad diff in a batch can't leave
    the workspace partially modified with no clear record of what
    happened — the caller gets a clean exception and an untouched
    workspace, not a half-applied migration.
    """
    os.makedirs(workspace_root, exist_ok=True)

    resolved: list[tuple[str, FileDiff]] = [
        (_resolve_safe_path(workspace_root, diff.path), diff) for diff in diffs
    ]

    written: list[str] = []
    for full_path, diff in resolved:
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(diff.content)
        written.append(diff.path)

    return written
