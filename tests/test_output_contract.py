import pytest

from app.graph.build import build_graph
from app.graph.nodes.editor import build_editor_node
from app.graph.state import BudgetState, FileDiff, MigrationPhase, TaskStatus
from app.sandbox.workspace import UnsafeDiffPathError, apply_diffs
from tests.test_comprehension_node import FakeExtractor, _write_spring_repo
from tests.test_editor_node import FakeCodeGenerator, _sample_task
from tests.test_graph_integration import FakeSandboxRunner, _base_config


@pytest.mark.parametrize("paths", [
    [], ["app/routers/order.py", "tests/test_health.py"], ["app/routers/order.py"] * 2,
    ["app/routers/../routers/order.py"], [".github/workflows/build.yml"], ["wrong.py"],
])
@pytest.mark.asyncio
async def test_editor_rejects_unassigned_output_and_charges_call(paths):
    class WrongFiles(FakeCodeGenerator):
        async def generate(self, prompt):
            response = await super().generate(prompt)
            response.result.files = [FileDiff(path=p, content="content") for p in paths]
            return response

    result = await build_editor_node(WrongFiles())({
        "budget": BudgetState(max_usd=10), "current_task": _sample_task(),
    })
    assert result["tasks"][0].status == TaskStatus.RETRYING
    assert result["budget_deltas"] == [0.02]
    assert "editor_results" not in result


def test_internal_symlink_cannot_redirect_writes_to_tests(tmp_path):
    original = tmp_path / "tests.py"
    original.write_text("unchanged")
    (tmp_path / "router.py").symlink_to(original)
    with pytest.raises(UnsafeDiffPathError):
        apply_diffs(str(tmp_path), [FileDiff(path="router.py", content="changed")])
    assert original.read_text() == "unchanged"


@pytest.mark.asyncio
async def test_exhausted_editor_stops_without_sandbox_or_publish(tmp_path):
    _write_spring_repo(str(tmp_path))
    sandbox = FakeSandboxRunner()
    graph = build_graph(extractor=FakeExtractor(), code_generator=FakeCodeGenerator(fail=True),
                        sandbox_runner=sandbox)
    result = await graph.ainvoke({
        "config": _base_config(str(tmp_path), "unused"), "budget": BudgetState(max_usd=10),
    })
    assert result["phase"] == MigrationPhase.NEEDS_HUMAN
    assert not sandbox.calls
    assert not result.get("pr_draft") and not result.get("output_files")
