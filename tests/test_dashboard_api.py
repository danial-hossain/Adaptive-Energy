import json
import builtins
import io
import pytest
import yaml
from src.dashboard.api import DATA_SOURCE, APIRequestHandler

def test_api_data_source_loads_registry():
    reg = DATA_SOURCE.get_registry()
    assert "zero_action" in reg
    assert "mpc_gnn_transformer" in reg
    assert reg["mpc_gnn_transformer"]["causality"] == "strictly_causal"

@pytest.mark.requires_colab_artifacts(
    "results/part8_comparative_benchmark/test_evaluation/test_benchmark_results.json"
)
def test_api_data_source_loads_test_benchmark():
    test_res = DATA_SOURCE.get_test_benchmark()
    assert test_res.get("all_succeeded") is True
    results = test_res.get("results", {})
    assert len(results) == 7
    assert "mpc_gnn_transformer" in results
    gnn_m = results["mpc_gnn_transformer"]["metrics"]
    assert gnn_m["inventory_adjusted_cost_usd"] == pytest.approx(36532.73, abs=0.01)

@pytest.mark.requires_colab_artifacts(
    "results/part8_comparative_benchmark/benchmark_table.json"
)
def test_api_data_source_loads_val_benchmark():
    val_res = DATA_SOURCE.get_val_benchmark()
    assert len(val_res) == 7
    assert "mpc_gnn_transformer" in val_res
    gnn_val = val_res["mpc_gnn_transformer"]["metrics"]
    assert gnn_val["inventory_adjusted_cost_usd"] == pytest.approx(43702.87, abs=0.01)

@pytest.mark.requires_colab_artifacts(
    "results/part8_comparative_benchmark/test_evaluation/mpc_gnn_transformer/hourly_records.json"
)
def test_api_data_source_loads_hourly_records():
    hourly = DATA_SOURCE.get_hourly_records("mpc_gnn_transformer", partition="test")
    assert hourly is not None
    assert len(hourly) == 1313
    first_step = hourly[0]
    assert "campus_demand_kw" in first_step
    assert "battery_actual_kw" in first_step
    assert "battery_soc_after" in first_step


def test_api_data_source_loads_cvar_results():
    cvar_res = DATA_SOURCE.get_cvar_results()
    assert "normal" in cvar_res
    assert "compound_adverse" in cvar_res
    assert "mpc_cvar_neutral" in cvar_res["normal"]
    assert "mpc_cvar_averse" in cvar_res["compound_adverse"]

    tradeoff = DATA_SOURCE.get_cvar_tradeoff()
    assert len(tradeoff) >= 5
    assert tradeoff[0]["risk_aversion_lambda"] == 0.0


def test_api_data_source_loads_dro_results():
    dro_res = DATA_SOURCE.get_dro_results()
    assert "normal" in dro_res
    assert "compound_adverse" in dro_res
    assert "mpc_dro_robust" in dro_res["normal"]
    assert "mpc_dro_robust" in dro_res["compound_adverse"]

    sweep = DATA_SOURCE.get_dro_ambiguity_sweep()
    assert len(sweep) >= 5
    assert sweep[0]["ambiguity_radius_epsilon"] == 0.0


def test_api_data_source_loads_adaptive_results():
    adaptive_res = DATA_SOURCE.get_adaptive_results()
    assert "normal" in adaptive_res
    assert "compound_adverse" in adaptive_res
    assert "adaptive_policy_selector" in adaptive_res["normal"]
    assert "adaptive_policy_selector" in adaptive_res["compound_adverse"]

    traj = DATA_SOURCE.get_adaptive_trajectory()
    assert len(traj) > 0
    first_step = traj[0]
    assert "selected_controller_id" in first_step
    assert "regime_name" in first_step
    assert "rationale" in first_step


def test_assistant_orchestrator_integration(monkeypatch):
    from src.assistant.rag import RetrievedChunk
    from src.assistant.orchestrator import ASSISTANT_ORCHESTRATOR

    chunk = RetrievedChunk("api-test", "Verified project reference.", "README.md", "Overview", 0.1, 0.9)
    monkeypatch.setattr(
        "src.assistant.orchestrator.RAG_PIPELINE.retrieve",
        lambda *args, **kwargs: [chunk],
    )
    res = ASSISTANT_ORCHESTRATOR.answer_query("What is the battery inverter power limit?")
    assert res["status"] in ("success", "offline_fallback", "fallback_on_error")
    assert "150" in res["answer"]
    assert len(res["sources"]) > 0
    assert "data_provenance" in res


def test_assistant_registry_and_document_corpus():
    from src.assistant.mcp_server import list_registered_tools
    from src.assistant.rag import CONFIG_PATH, CORE_DOCS, ROOT, ProjectRAGPipeline

    tools = list_registered_tools()
    assert len(tools) == 18
    assert "search_project_docs" in {tool["name"] for tool in tools}
    assert "get_meta_selector_results" in {tool["name"] for tool in tools}

    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    chunks = sum(
        len(
            ProjectRAGPipeline.chunk_markdown(
                (ROOT / path).read_text(encoding="utf-8"),
                path,
                chunk_size=config["chunking"]["max_size_chars"],
                overlap=config["chunking"]["overlap_chars"],
            )
        )
        for path in CORE_DOCS
    )
    assert chunks >= 200


def test_meta_selector_results_endpoint_exposes_synthetic_evaluation(monkeypatch):
    handler = APIRequestHandler.__new__(APIRequestHandler)
    payload = {}
    monkeypatch.setattr(handler, "send_json", lambda value, status=200: payload.update(value))

    handler.handle_meta_selector_results()

    assert payload["status"] == "success"
    assert payload["synthetic"] is True
    assert payload["data"]["experiment"]["heldout_episodes"] == 40
    assert "meta_knn" in payload["data"]["evaluation"]["strategies"]


def test_meta_selector_import_error_returns_service_unavailable(monkeypatch):
    from src.assistant.mcp_server import get_meta_selector_results

    handler = APIRequestHandler.__new__(APIRequestHandler)
    response = {}
    monkeypatch.setattr(
        handler,
        "send_json",
        lambda value, status=200: response.update({"body": value, "status": status}),
    )
    real_import = builtins.__import__

    def reject_summary_loader(name, *args, **kwargs):
        if name == "src.results.meta_selector_summary":
            raise ImportError("results loader unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_summary_loader)
    handler.handle_meta_selector_results()
    assert response["status"] == 503
    assert response["body"]["status"] == "unavailable"
    assert "lightweight results loader" in response["body"]["error"]

    result = get_meta_selector_results()
    assert result["status"] == "unavailable"
    assert "lightweight results loader" in result["error"]


def test_assistant_status_does_not_import_optional_research_dependencies(monkeypatch):
    from src.assistant.energy_assistant import OLLAMA_SERVICE

    handler = APIRequestHandler.__new__(APIRequestHandler)
    payload = {}
    monkeypatch.setattr(handler, "send_json", lambda value, status=200: payload.update(value))
    monkeypatch.delenv("ENERGY_ASSISTANT_PROVIDER", raising=False)
    monkeypatch.setattr(OLLAMA_SERVICE, "status", lambda: {
        "available": False,
        "models": [],
        "model": "qwen2.5:3b",
        "configured_model_available": False,
    })
    real_import = builtins.__import__

    def reject_optional_imports(name, *args, **kwargs):
        if name in {"src.assistant.mcp_server", "src.assistant.rag"}:
            raise ModuleNotFoundError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_optional_imports)
    handler.handle_assistant_status()
    assert payload["status"] == "online"
    assert payload["default_provider"] == "gemini"
    assert payload["providers"]["ollama"]["available"] is False
    assert "gemini" in payload["providers"]


def test_agent_chat_api_passes_validated_payload_to_agent(monkeypatch):
    from src.assistant import agent

    handler = APIRequestHandler.__new__(APIRequestHandler)
    body = json.dumps({"message": "Plan a schedule", "provider": "ollama", "model": "qwen2.5:3b"}).encode()
    handler.headers = {"Content-Length": str(len(body))}
    handler.rfile = io.BytesIO(body)
    response = {}
    monkeypatch.setattr(handler, "send_json", lambda value, status=200: response.update({"body": value, "status": status}))

    async def fake_agent_chat(message, provider, model, history=None):
        return {"status": "success", "answer": message, "provider": provider, "model": model}

    monkeypatch.setattr(agent, "run_agent_chat", fake_agent_chat)
    handler.handle_agent_chat()

    assert response["status"] == 200
    assert response["body"]["answer"] == "Plan a schedule"
    assert response["body"]["provider"] == "ollama"


def test_agent_chat_failure_returns_safe_plain_assistant_fallback(monkeypatch):
    from src.assistant import agent, energy_assistant

    handler = APIRequestHandler.__new__(APIRequestHandler)
    body = json.dumps({"message": "Explain battery state of charge", "provider": "gemini"}).encode()
    handler.headers = {"Content-Length": str(len(body))}
    handler.rfile = io.BytesIO(body)
    response = {}
    monkeypatch.setattr(handler, "send_json", lambda value, status=200: response.update({"body": value, "status": status}))

    async def failing_agent(*args, **kwargs):
        raise RuntimeError("private provider failure")

    monkeypatch.setattr(agent, "run_agent_chat", failing_agent)
    monkeypatch.setattr(
        energy_assistant,
        "answer_energy_query",
        lambda **kwargs: {"status": "success", "answer": "It indicates the remaining share of capacity."},
    )

    handler.handle_agent_chat()

    assert response["status"] == 200
    assert response["body"]["status"] == "error"
    assert "plain assistant can still help" in response["body"]["answer"]
    assert "remaining share of capacity" in response["body"]["answer"]
    assert "private provider failure" not in json.dumps(response["body"])


def test_agent_approval_api_routes_to_approval_handler(monkeypatch):
    from src.assistant import agent

    handler = APIRequestHandler.__new__(APIRequestHandler)
    body = json.dumps({"action_id": "a" * 32, "decision": "reject"}).encode()
    handler.headers = {"Content-Length": str(len(body))}
    handler.rfile = io.BytesIO(body)
    response = {}
    monkeypatch.setattr(handler, "send_json", lambda value, status=200: response.update({"body": value, "status": status}))

    async def fake_approve(action_id, decision):
        return {"status": "rejected", "action_id": action_id, "decision": decision}

    monkeypatch.setattr(agent, "approve_action", fake_approve)
    handler.handle_agent_approve()

    assert response["body"] == {"status": "rejected", "action_id": "a" * 32, "decision": "reject"}



