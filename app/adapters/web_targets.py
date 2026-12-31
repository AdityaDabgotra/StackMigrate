"""Backend targets with explicit contracts for registering migrated routes."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from app.adapters.fastapi_target.test_adapter import FastAPITargetAdapter
from app.adapters.target_synthesis_base import TargetSynthesisAdapter
from app.adapters.target_test_base import TargetTestAdapter
from app.core.text import slugify
from app.graph.state import SemanticUnit, SemanticUnitKind as Kind, TestOutcome

_FOLDERS = {
    Kind.ENDPOINT: "routes", Kind.SERVICE: "services", Kind.REPOSITORY: "repositories",
    Kind.DATA_MODEL: "models", Kind.MIDDLEWARE: "middleware", Kind.CONFIG: "config",
    Kind.UTILITY: "utils", Kind.BEHAVIOR: "modules",
}


class WebTarget(TargetSynthesisAdapter):
    root: str
    extension: str
    conventions: dict[Kind, str]
    language: str

    def suggest_target_path(self, unit: SemanticUnit) -> str:
        name = getattr(unit.payload, "name", None) or unit.id
        if unit.kind == Kind.ENDPOINT and unit.source_files:
            name = PurePosixPath(unit.source_files[0]).stem.removesuffix("Controller")
        stem = slugify(name) or "module"
        if stem[0].isdigit():
            stem = "module_" + stem
        return f"{self.root}/{_FOLDERS[unit.kind]}/{stem}.{self.extension}"

    def convention_notes(self, kind: Kind) -> str:
        return f"{self.display_name} ({self.language}). " + self.conventions.get(
            kind, "Use a side-effect-free helper module. Read configuration from the environment."
        )


class FlaskSynthesis(WebTarget):
    stack_key, display_name = "flask", "Flask"
    root, extension, language = "app", "py", "Python 3.12, Flask 3, absolute imports from app"
    conventions = {
        Kind.ENDPOINT: "Export bp = Blueprint(__name__.split('.')[-1], __name__). Use full paths and Flask converters. "
                       "Read request.args and request.get_json(), preserve status codes, enforce access checks.",
        Kind.SERVICE: "Use plain functions with explicit dependencies and no global mutable state.",
        Kind.REPOSITORY: "Use parameterized sqlite3 statements with an injected connection and transactions.",
        Kind.DATA_MODEL: "Use dataclasses with explicit validation and serializable fields.",
        Kind.MIDDLEWARE: "Use a functools.wraps view decorator or a before_request function.",
    }


class ExpressSynthesis(WebTarget):
    stack_key, display_name = "express", "Express"
    root, extension, language = "src", "js", "Node 22, Express 5, CommonJS, relative require paths"
    conventions = {
        Kind.ENDPOINT: "Export an express.Router() directly via module.exports. Use full paths with :param "
                       "segments, req.params/query/body, status and json. Preserve auth. Do not listen on a port.",
        Kind.SERVICE: "Export named async functions via module.exports, injecting dependencies explicitly.",
        Kind.REPOSITORY: "Use an injected database client with parameterized queries and explicit transactions.",
        Kind.DATA_MODEL: "Export validation and serialization functions. Allow-list accepted fields.",
        Kind.MIDDLEWARE: "Export a (req, res, next) handler. Return after responding and forward errors to next.",
    }


class FlaskTests(FastAPITargetAdapter):
    stack_key, display_name = "flask", "Flask"


class ExpressTests(TargetTestAdapter):
    stack_key, display_name = "express", "Express"
    base_docker_image = "node:22-bookworm-slim"
    manifest = "package.json"

    def install_command(self) -> list[str]:
        return ["npm", "install", "--ignore-scripts", "--no-fund", "--no-audit", "--cache=/tmp/npm"]

    def test_command(self) -> list[str]:
        return ["node", "--test", "--test-reporter=tap"]

    def parse_test_output(self, stdout: str, exit_code: int) -> tuple[TestOutcome, list[str]]:
        failed = re.findall(r"^not ok \d+ - (.+)$", stdout, re.MULTILINE)
        if exit_code or failed:
            return TestOutcome.FAILED, failed
        if not re.search(r"^# pass [1-9]\d*\s*$", stdout, re.MULTILINE):
            return TestOutcome.ERROR, []
        return TestOutcome.PASSED, []
