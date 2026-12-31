"""Exercise every built-in pairing independently of live model quality."""

from pathlib import Path

import pytest

from app.adapters.registry import get_source_adapter
from app.adapters.target_registry import get_target_test_adapter
from app.core.llm import (
    EditorGenerationResult, EditorResponse, ExtractionResponse, FileExtractionResult, RawExtractedUnit,
)
from app.graph.build import build_graph
from app.graph.state import BudgetState, EndpointUnit, FileDiff, MigrationPhase, SemanticUnitKind
from app.services.repo_prep import GitRepoPreparer
from app.services.scaffolds import SCAFFOLDS
from tests.test_graph_integration import FakeSandboxRunner, _base_config
from tests.test_web_targets import _ROUTES

# Small route declarations in each framework. The model is a deterministic
# fixture so this verifies the entire adapter path without external spend.
_SOURCES = {
    "springboot": ("src/main/java/orders/OrderController.java", '@GetMapping("/orders")'),
    "express": ("src/orders/order.js", 'router.get("/orders", orders);'),
    "nestjs": ("src/orders/order.ts", '@Get("/orders")'),
    "fastapi": ("app/orders/order.py", '@router.get("/orders")'),
    "flask": ("app/orders/order.py", '@bp.get("/orders")'),
    "django": ("orders/order.py", 'path("orders", views.orders)'),
    "rails": ("orders/order.rb", 'get "/orders", to: "orders#index"'),
    "laravel": ("orders/order.php", "Route::get('/orders', Orders::class);"),
    "aspnetcore": ("Orders/Order.cs", 'app.MapGet("/orders", Orders);'),
    "gin": ("orders/order.go", 'r.GET("/orders", orders)'),
    "axum": ("src/orders/order.rs", 'Router::new().route("/orders", get(orders))'),
}


class RouteModel:
    def __init__(self, source, target):
        self.source = source
        self.target = target

    async def extract(self, prompt):
        assert get_source_adapter(self.source).display_name in prompt
        assert "SOURCE_ONLY" in prompt and "OUT_OF_SCOPE" not in prompt
        unit = RawExtractedUnit(
            name="orders", kind=SemanticUnitKind.ENDPOINT,
            payload=EndpointUnit(name="orders", http_method="GET", path="/orders",
                                 description="Order list", business_logic_summary="Return status ok"),
        )
        return ExtractionResponse(FileExtractionResult(units=[unit]), 0.01, 20, 20)

    async def generate(self, prompt):
        path, code = _ROUTES[self.target]
        assert "GET /orders" in prompt and path in prompt
        assert "SOURCE_ONLY" not in prompt
        return EditorResponse(
            result=EditorGenerationResult(files=[FileDiff(path=path, content=code)], notes="fixture"),
            cost_usd=0.02, input_tokens=20, output_tokens=20,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("source", _SOURCES)
@pytest.mark.parametrize("target", _ROUTES)
async def test_migration_matrix(tmp_path, source, target):
    src = tmp_path / "source"
    filename, declaration = _SOURCES[source]
    route = src / filename
    route.parent.mkdir(parents=True)
    route.write_text(declaration + "  # SOURCE_ONLY")
    sibling = src / ("billing" + route.suffix)
    sibling.write_text("OUT_OF_SCOPE")
    dst = await GitRepoPreparer(str(tmp_path)).prepare_target(repo_url=None, target_stack=target, run_id="matrix")
    model = RouteModel(source, target)
    sandbox = FakeSandboxRunner()
    graph = build_graph(extractor=model, code_generator=model, sandbox_runner=sandbox)
    config = dict(_base_config(str(src), dst), source_stack=source, target_stack=target,
                  scope_description="OrderController" if source == "springboot" else "path:" + filename)
    state = await graph.ainvoke({
        "config": config, "budget": BudgetState(max_usd=1), "scaffold": SCAFFOLDS[target],
    })
    assert state["phase"] == MigrationPhase.DONE, state.get("error_log")
    assert state["budget"].llm_calls_made == 2
    assert state["comprehension"].source_stack == source
    assert len(sandbox.calls) == 1
    assert get_target_test_adapter(target).stack_key == target
    path, content = _ROUTES[target]
    assert state["output_files"] == {**SCAFFOLDS[target], path: content}
    for name, body in state["output_files"].items():
        assert (Path(dst) / name).read_text() == body
