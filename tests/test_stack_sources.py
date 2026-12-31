import pytest
from fastapi.testclient import TestClient

from app.adapters.registry import get_source_adapter
from app.adapters.scoped import READERS, ScopeError
from app.api.app import create_app
from app.graph.build import build_graph
from app.graph.state import BudgetState, MigrationPhase
from tests.test_api import FakeTaskSubmitter, _request_payload
from tests.test_comprehension_node import FakeExtractor, _write_spring_repo
from tests.test_graph_integration import FakeSandboxRunner, _base_config


@pytest.mark.parametrize("reader", READERS, ids=lambda r: r.stack_key)
def test_scoped_reader(tmp_path, reader):
    adapter = get_source_adapter(reader.stack_key)
    suffix = reader.extensions[0]
    for stem in ("orders/handler", "users/view", "orders/test_handler", "orders/view.spec",
                 "orders/vendor/lib", "orders/.private/file", "orders/other"):
        path = tmp_path / (stem + suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("source here")
    files = adapter.discover_files(str(tmp_path), "migrate the orders module only")
    assert [f.relative_path for f in files] == ["orders/handler" + suffix, "orders/other" + suffix]
    assert adapter.discover_files(str(tmp_path), "path:orders") == files
    assert adapter.discover_files(str(tmp_path), "path:orders/handler" + suffix) == files[:1]
    assert adapter.discover_files(str(tmp_path), "path:order") == []
    assert adapter.discover_files(str(tmp_path), "missing") == []
    prompt = adapter.build_extraction_prompt(files[0])
    assert reader.guidance in prompt and "source here" in prompt
    assert adapter.guess_unit_name(files[0]) == "handler"


def test_discovery_ignores_links_and_limits_reads(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    outside = tmp_path / "private.py"
    outside.write_text("sensitive")
    (src / "link.py").symlink_to(outside)
    (src / "nested").symlink_to(tmp_path, target_is_directory=True)
    adapter = get_source_adapter("django")
    assert adapter.discover_files(str(src), "*") == []
    (src / "big.py").write_bytes(b"x" * 262145)
    with pytest.raises(ScopeError):
        adapter.discover_files(str(src), "*")


def test_stack_catalog_and_validation():
    submitter = FakeTaskSubmitter()
    client = TestClient(create_app(task_submitter=submitter, api_key="key"))
    assert client.get("/stacks").status_code in {401, 403}
    client.headers.update({"X-API-Key": "key"})
    catalog = client.get("/stacks").json()
    assert {"springboot", "express", "flask"} <= set(catalog["sources"])
    assert "fastapi" in catalog["targets"]
    for key in ("source_stack", "target_stack"):
        assert client.post("/migrations", json=_request_payload(**{key: "unknown"})).status_code == 422
    assert not submitter.calls
    assert client.post("/migrations", json=_request_payload(source_stack="express")).status_code == 202


@pytest.mark.asyncio
async def test_extraction_respects_call_cap_before_next_file(tmp_path):
    _write_spring_repo(str(tmp_path))
    extractor = FakeExtractor()
    sandbox = FakeSandboxRunner()
    graph = build_graph(extractor=extractor, sandbox_runner=sandbox)
    budget = BudgetState(max_usd=5, max_llm_calls=2)
    assert budget.affordable_calls(10) == 2
    result = await graph.ainvoke({"config": _base_config(str(tmp_path), "unused"), "budget": budget})
    assert result["phase"] == MigrationPhase.ABORTED_BUDGET
    assert len(extractor.calls) == result["budget"].llm_calls_made == 2
    assert not sandbox.calls


@pytest.mark.asyncio
async def test_empty_scope_stops_before_testing(tmp_path):
    sandbox = FakeSandboxRunner()
    graph = build_graph(extractor=FakeExtractor(), sandbox_runner=sandbox)
    config = dict(_base_config(str(tmp_path), "unused"), source_stack="express")
    result = await graph.ainvoke({"config": config, "budget": BudgetState(max_usd=5)})
    assert result["phase"] == MigrationPhase.NEEDS_HUMAN
    assert result["budget"].llm_calls_made == 0
    assert not sandbox.calls
