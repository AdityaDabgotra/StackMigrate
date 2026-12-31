"""Stage only registry dependencies for the networked container."""

from __future__ import annotations

import json
import re
from pathlib import Path

# Reject local paths, URLs, installer options, extra indexes and includes.
_PYTHON = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[A-Za-z0-9_,.-]+\])?"
    r"(?:\s*(?:==|!=|~=|>=|<=|>|<)\s*[A-Za-z0-9.*+!-]+"
    r"(?:\s*,\s*(?:==|!=|~=|>=|<=|>|<)\s*[A-Za-z0-9.*+!-]+)*)?"
)
_PACKAGE = re.compile(r"(?:@[a-z0-9][a-z0-9_.-]*/)?[a-z0-9][a-z0-9_.-]*")
_VERSION = re.compile(r"[~^=<>0-9.* xX|+-]+(?:-[a-zA-Z0-9.-]+)?")


def stage_manifest(workspace: Path, deps: Path, name: str) -> None:
    if name not in ("requirements.txt", "package.json"):
        raise ValueError("Unsupported dependency manifest")
    source = workspace / name
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 262144:
        raise ValueError(f"Expected a regular {name} file under 256 KiB")
    content = source.read_text(encoding="utf-8")
    if name == "requirements.txt":
        specs = [line.split("#", 1)[0].strip() for line in content.splitlines()]
        if any(spec and not _PYTHON.fullmatch(spec) for spec in specs):
            raise ValueError("Only simple Python registry requirements are supported")
        content = "\n".join(specs) + "\n"
    else:
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("Expected an npm package object")
        clean = {"name": "sandbox", "private": True}
        for key in ("dependencies", "devDependencies"):
            entries = data.get(key, {})
            if not isinstance(entries, dict) or any(
                not _PACKAGE.fullmatch(package) or not isinstance(version, str) or not _VERSION.fullmatch(version)
                for package, version in entries.items()
            ):
                raise ValueError("Only npm registry dependencies with numeric version ranges are supported")
            clean[key] = entries
        content = json.dumps(clean)
    (deps / name).write_text(content, encoding="utf-8")
