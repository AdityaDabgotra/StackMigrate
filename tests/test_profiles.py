import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.adapters.profiles import PROFILES, ProfileSynthesis, ProfileTests, Profiles
from app.adapters.registry import SOURCE_ADAPTERS
from app.adapters.target_registry import TARGET_SYNTHESIS_ADAPTERS, TARGET_TEST_ADAPTERS
from app.api.app import create_app
from app.core.llm import (
    EditorGenerationResult, EditorResponse, ExtractionResponse, FileExtractionResult, RawExtractedUnit,
)
from app.graph.build import build_graph
from app.graph.state import BehaviorUnit, BudgetState, FileDiff, MigrationPhase, SemanticUnitKind, TestOutcome
from app.sandbox.docker_runner import DockerSandboxRunner
from tests.test_api import FakeTaskSubmitter, _request_payload
from tests.test_graph_integration import _base_config

EXAMPLE = json.loads((Path(__file__).parents[1] / "examples/profiles.json").read_text())
SOURCE, TARGET = "ts-library", "node-library"


@pytest.fixture
def profiles(monkeypatch):
    config = Profiles.model_validate(EXAMPLE)
    profile = config.targets[TARGET]
    monkeypatch.setitem(PROFILES.targets, TARGET, profile)
    monkeypatch.setitem(SOURCE_ADAPTERS, SOURCE, config.sources[SOURCE].reader(SOURCE))
    monkeypatch.setitem(TARGET_SYNTHESIS_ADAPTERS, TARGET, ProfileSynthesis(TARGET, profile))
    monkeypatch.setitem(TARGET_TEST_ADAPTERS, TARGET, ProfileTests(TARGET, profile))
    return TARGET_TEST_ADAPTERS[TARGET]


@pytest.mark.parametrize("field,value", [
    ("directory", "../outside"), ("directory", ".github/workflows"), ("directory", "/app"),
    ("extension", ".js/../x"), ("command", "node --test"), ("command", []),
    ("image", "untagged"), ("success_marker", ""), ("network", True),
])
def test_invalid_profiles_fail_closed(field, value):
    target = {**EXAMPLE["targets"][TARGET], field: value}
    with pytest.raises(ValidationError):
        Profiles.model_validate({"targets": {TARGET: target}})


def test_custom_target_requires_checkout(profiles):
    client = TestClient(create_app(task_submitter=FakeTaskSubmitter()))
    assert TARGET in client.get("/stacks").json()["requires_target_repo"]
    payload = _request_payload(source_stack=SOURCE, target_stack=TARGET)
    assert client.post("/migrations", json=payload).status_code == 422
    payload["target_repo_url"] = "https://example.com/target.git"
    assert client.post("/migrations", json=payload).status_code == 202


def test_profile_requires_marker_and_zero_exit(profiles, tmp_path, monkeypatch):
    assert profiles.parse_test_output("# pass 10", 0)[0] == TestOutcome.ERROR
    assert profiles.parse_test_output("# pass 1", 1)[0] == TestOutcome.FAILED
    runner = DockerSandboxRunner()
    calls = []

    def execute(kwargs, timeout):
        calls.append(kwargs)
        return "# pass 1\n", 0, 0.1

    monkeypatch.setattr(runner, "_run_container", execute)
    result = runner.run(workspace_root=str(tmp_path), adapter=profiles)
    assert result.test_result.outcome == TestOutcome.PASSED
    assert len(calls) == 1 and calls[0]["network_disabled"]
    assert calls[0]["command"] == ["node", "--test", "--test-reporter=tap"]
    assert all(mount["mode"] == "ro" for mount in calls[0]["volumes"].values())


class FixtureModel:
    async def extract(self, prompt):
        assert "export function double" in prompt
        unit = RawExtractedUnit(
            name="double", kind=SemanticUnitKind.BEHAVIOR,
            payload=BehaviorUnit(name="double", public_interface="double(number) -> number",
                                 behavior="Return twice the input, preserving sign"),
        )
        return ExtractionResponse(FileExtractionResult(units=[unit]), 0.01, 10, 10)

    async def generate(self, prompt):
        assert "CommonJS" in prompt and "preserving sign" in prompt
        assert "export function double" not in prompt
        diff = FileDiff(path="src/double.js", content="module.exports = n => n * 2;")
        return EditorResponse(result=EditorGenerationResult(files=[diff], notes="fixture"),
                              cost_usd=0.01, input_tokens=10, output_tokens=10)


@pytest.mark.skipif(
    os.getenv("STACKMIGRATE_DOCKER_TESTS") != "1"
    and not (os.getenv("GITHUB_ACTIONS") == "true" and sys.version_info[:2] == (3, 12)),
    reason="Requires a local Docker engine",
)
@pytest.mark.asyncio
async def test_custom_pair_through_real_graph_and_offline_sandbox(profiles, tmp_path):
    src = tmp_path / "source"
    dst = tmp_path / "target"
    src.mkdir()
    dst.mkdir()
    (src / "double.ts").write_text("export function double(n: number) { return 2 * n; }")
    (dst / "double.test.js").write_text("""
const assert = require("node:assert/strict");
const double = require("./src/double");
require("node:test")("double", () => {
  for (const n of [0, 1, -8, 2.5]) assert.equal(double(n), 2 * n);
});
""")
    config = dict(_base_config(str(src), str(dst)), source_stack=SOURCE,
                  target_stack=TARGET, scope_description="path:double.ts")
    model = FixtureModel()
    graph = build_graph(extractor=model, code_generator=model, sandbox_runner=DockerSandboxRunner())
    result = await graph.ainvoke({"config": config, "budget": BudgetState(max_usd=1)})
    assert result["phase"] == MigrationPhase.DONE, result.get("error_log")
    assert result["full_suite_result"].outcome == TestOutcome.PASSED
    assert list(result["output_files"]) == ["src/double.js"]
