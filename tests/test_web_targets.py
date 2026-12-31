import json
import os
import sys
from pathlib import Path

import pytest

from app.adapters.target_registry import get_target_test_adapter
from app.graph.nodes.synthesis import run_synthesis
from app.graph.state import TestOutcome
from app.sandbox.docker_runner import DockerSandboxRunner
from app.sandbox.manifests import stage_manifest
from app.services.repo_prep import GitRepoPreparer
from tests.test_synthesis_node import _sample_comprehension


@pytest.mark.parametrize("stack,path,export", [
    ("flask", "app/routes/order.py", "Blueprint"),
    ("express", "src/routes/order.js", "module.exports"),
    ("fastapi", "app/routers/order.py", "APIRouter"),
])
def test_target_plans(stack, path, export):
    tasks = run_synthesis(_sample_comprehension(), stack)
    assert len(tasks) == 3
    task = next(t for t in tasks if t.target_files[0].path == path)
    assert len(task.source_unit_ids) == 2
    assert export in task.synthesis_instructions
    assert "services/order_service" in task.synthesis_instructions
    assert len(task.depends_on_task_ids) == 1


def test_node_requires_real_pass():
    adapter = get_target_test_adapter("express")
    assert adapter.parse_test_output("# pass 0", 0) == (TestOutcome.ERROR, [])
    assert adapter.parse_test_output("not ok 1 - bad route", 1) == (TestOutcome.FAILED, ["bad route"])
    assert adapter.parse_test_output("# pass 1\n", 0) == (TestOutcome.PASSED, [])
    assert "--ignore-scripts" in adapter.install_command()


@pytest.mark.parametrize("name,body", [
    ("requirements.txt", "--extra-index-url https://example.org"),
    ("requirements.txt", "package @ file:///tmp/pkg"),
    ("package.json", '{"dependencies":{"pkg":"file:../local"}}'),
    ("package.json", '{"dependencies":{"pkg":"https://example.org"}}'),
])
def test_reject_non_registry_dependencies(tmp_path, name, body):
    (tmp_path / name).write_text(body)
    with pytest.raises(ValueError):
        stage_manifest(tmp_path, tmp_path / "unused", name)


def test_networked_setup_only_sees_registry_deps(tmp_path, monkeypatch):
    root = tmp_path / "target"
    root.mkdir()
    (root / "package.json").write_text(json.dumps({
        "dependencies": {"express": "^5.1.0"}, "scripts": {"install": "unused"},
    }))
    (root / ".npmrc").write_text("ignored")
    (root / "app.js").write_text("private")
    runner = DockerSandboxRunner()
    mounts = []

    def run(kwargs, timeout):
        volumes = kwargs["volumes"]
        if not mounts:
            assert not kwargs["network_disabled"] and len(volumes) == 1
            deps = Path(next(iter(volumes)))
            assert list(deps.iterdir()) == [deps / "package.json"]
            assert "scripts" not in json.loads((deps / "package.json").read_text())
            mounts.append(deps)
        else:
            assert kwargs["network_disabled"]
            assert volumes[str(mounts[0])] == {"bind": "/deps", "mode": "ro"}
            assert volumes[str(root.resolve())]["mode"] == "ro"
        return "# pass 1", 0, 0.2

    monkeypatch.setattr(runner, "_run_container", run)
    result = runner.run(workspace_root=str(root), adapter=get_target_test_adapter("express"))
    assert result.test_result.outcome == TestOutcome.PASSED
    assert not mounts[0].exists()


# Fixed fixtures only. The target runtime, dependency installation, route
# registration and HTTP request all run in the actual Docker sandbox.
_ROUTES = {
    "fastapi": ("app/routers/order.py", """from fastapi import APIRouter
router = APIRouter()
@router.get("/orders")
def orders():
    return {"status": "ok"}
"""),
    "flask": ("app/routes/order.py", """from flask import Blueprint
bp = Blueprint(__name__.split('.')[-1], __name__)
@bp.get("/orders")
def orders():
    return {"status": "ok"}
"""),
    "express": ("src/routes/order.js", """const router = require("express").Router();
router.get("/orders", (req, res) => res.json({status: "ok"}));
module.exports = router;
"""),
}


@pytest.mark.skipif(
    os.getenv("STACKMIGRATE_DOCKER_TESTS") != "1"
    and not (os.getenv("GITHUB_ACTIONS") == "true" and sys.version_info[:2] == (3, 12)),
    reason="Docker integration runs on Python 3.12 in Actions or with STACKMIGRATE_DOCKER_TESTS=1",
)
@pytest.mark.asyncio
@pytest.mark.parametrize("stack", _ROUTES)
async def test_sandbox_serves_migrated_route(tmp_path, stack):
    target = Path(await GitRepoPreparer(str(tmp_path)).prepare_target(
        repo_url=None, target_stack=stack, run_id="sandbox",
    ))
    path, body = _ROUTES[stack]
    route = target / path
    route.parent.mkdir(parents=True)
    route.write_text(body)
    health = target / ("test/health.test.js" if stack == "express" else "tests/test_health.py")
    probe = health.with_name(health.name.replace("health", "orders"))
    probe.write_text(health.read_text().replace("health", "orders"))
    runner = DockerSandboxRunner()
    result = runner.run(workspace_root=str(target), adapter=get_target_test_adapter(stack))
    assert result.setup_succeeded, result.setup_output
    assert result.test_result.outcome == TestOutcome.PASSED, result.test_result.raw_output
