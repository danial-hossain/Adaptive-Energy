"""Unit tests for Model Context Protocol (MCP) server tools."""

import asyncio
import json
from pathlib import Path
import re

import pytest

import src.assistant.mcp_server as mcp_module
from src.assistant.mcp_server import (
    ALLOWED_SIMULATION_CONTROLLERS,
    REQUIRES_APPROVAL,
    list_registered_tools,
    execute_tool,
    READ_ONLY_TOOLS,
    get_energy_status,
    get_forecast,
    run_simulation,
    get_simulation_results,
    get_system_overview,
    get_battery_status,
    get_risk_metrics,
    get_controller_comparison,
    get_risk_results,
    get_dro_results,
    get_adaptive_policy_results,
    get_meta_selector_results,
    get_forecast_metrics,
    get_simulation_metadata,
    get_research_limitations,
    get_energy_summary,
)
from src.assistant.orchestrator import AssistantOrchestrator


def test_mcp_tools_registration():
    tools = list_registered_tools()
    assert len(tools) == 18
    tool_names = {t["name"] for t in tools}
    expected = {
        "get_system_overview",
        "get_energy_summary",
        "get_forecast_metrics",
        "get_energy_status",
        "get_forecast",
        "run_simulation",
        "get_simulation_results",
        "get_battery_status",
        "get_risk_metrics",
        "get_controller_comparison",
        "get_risk_results",
        "get_dro_results",
        "get_adaptive_policy_results",
        "get_meta_selector_results",
        "get_simulation_metadata",
        "get_research_limitations",
        "search_knowledge_graph",
        "search_project_docs",
    }
    assert tool_names == expected
    assert REQUIRES_APPROVAL == {"run_simulation"}
    assert ALLOWED_SIMULATION_CONTROLLERS == {
        "zero_action",
        "price_aware_continuous",
        "price_aware_discrete",
        "self_consumption",
        "battery_preserving",
    }


def test_mcp_system_overview():
    data = get_system_overview()
    assert data["assets"]["battery_storage"]["max_charge_power_kw"] == 150.0
    assert data["assets"]["battery_storage"]["capacity_kwh"] == 500.0
    assert len(data["available_controllers"]) >= 7


def test_mcp_meta_selector_results_are_synthetic_and_held_out():
    result = get_meta_selector_results()
    assert result["status"] == "success"
    assert result["synthetic"] is True
    assert result["data"]["experiment"]["synthetic_episodes"] >= 200
    assert result["data"]["evaluation"]["partition"] == "held-out synthetic episodes only"
    assert "meta_knn" in result["data"]["evaluation"]["strategies"]
    assert execute_tool("get_meta_selector_results")["status"] == "success"


def test_mcp_battery_status(monkeypatch):
    monkeypatch.setattr(
        mcp_module,
        "get_energy_status",
        lambda **kwargs: {"status": "unavailable", "data": None, "source": "fixture", "synthetic": True},
    )
    status = get_battery_status()
    assert status["status"] == "partial"
    assert status["data"]["capacity_kwh"] == 500.0
    assert status["data"]["power_limits_kw"]["charge_max_kw"] == 150.0
    assert status["data"]["power_limits_kw"]["discharge_max_kw"] == 150.0
    assert status["data"]["soc_limits"]["min_soc"] == 0.10
    assert status["data"]["soc_limits"]["max_soc"] == 0.90


@pytest.mark.requires_colab_artifacts(
    "results/part8_comparative_benchmark/test_evaluation/test_benchmark_results.json"
)
def test_mcp_controller_comparison_test_partition():
    res = get_controller_comparison(partition="test")
    assert res["partition"].startswith("test")
    assert len(res["controllers"]) == 7
    
    # Verify GNN-MPC metrics
    gnn = next(c for c in res["controllers"] if c["controller_id"] == "mpc_gnn_transformer")
    assert gnn["adjusted_cost_usd"] == pytest.approx(36532.73, abs=0.01)
    assert gnn["battery_throughput_kwh"] == pytest.approx(31540.80, abs=0.01)


def test_mcp_risk_and_dro_results():
    risk = get_risk_results(condition="all")
    assert "conditions" in risk
    assert "pareto_frontier" in risk

    dro = get_dro_results(condition="all")
    assert "conditions" in dro
    assert "ambiguity_sweep" in dro


def test_mcp_adaptive_policy_results():
    adaptive = get_adaptive_policy_results()
    assert "regime_architecture" in adaptive
    assert "switching_profile_compound_stress" in adaptive
    assert adaptive["switching_profile_compound_stress"]["physical_violations"] == 0


def test_mcp_forecast_metrics():
    metrics = get_forecast_metrics()
    report = (Path(__file__).parents[1] / "docs" / "part5_completion_report.md").read_text(
        encoding="utf-8"
    )

    def report_metrics(method):
        match = re.search(
            rf"^\|\s*{re.escape(method)}\s*\|\s*\**([\d.]+)\**\s*\|\s*\**([\d.]+)\**\s*\|$",
            report,
            re.MULTILINE,
        )
        assert match, f"Missing {method} test metrics in Part 5 report"
        return {"mae": float(match.group(1)), "rmse": float(match.group(2))}

    assert metrics["evaluation_partition"] == "held-out test"
    assert metrics["aggregate_metrics_kw"]["gnn_transformer"] == report_metrics("GNN-Transformer")
    assert metrics["aggregate_metrics_kw"]["seasonal_persistence"] == report_metrics(
        "Seasonal persistence"
    )
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    assert (
        f"{metrics['aggregate_metrics_kw']['gnn_transformer']['mae']:.4f}/"
        f"{metrics['aggregate_metrics_kw']['gnn_transformer']['rmse']:.4f} kW"
    ) in readme
    assert (
        f"{metrics['aggregate_metrics_kw']['seasonal_persistence']['mae']:.4f}/"
        f"{metrics['aggregate_metrics_kw']['seasonal_persistence']['rmse']:.4f} kW"
    ) in readme
    part7 = (Path(__file__).parents[1] / "docs" / "part7_completion_report.md").read_text(
        encoding="utf-8"
    )
    assert "Part 7 report are from its **validation**" in " ".join(part7.split())


def test_offline_forecast_fallback_uses_mcp_metrics():
    answer = AssistantOrchestrator()._generate_offline_fallback(
        "forecast RMSE",
        [],
        {"get_forecast_metrics": get_forecast_metrics()},
    )

    assert "17.2082 kW" in answer
    assert "16.2025 kW" in answer
    assert "did not outperform it overall" in answer


def test_mcp_research_limitations():
    limits = get_research_limitations()
    assert len(limits["limitations"]) >= 4
    assert any("synthetic" in l.lower() for l in limits["limitations"])
    assert any("150" in l or "linear" in l.lower() for l in limits["limitations"])


def test_mcp_execute_tool_invalid_name():
    with pytest.raises(ValueError, match="Unknown tool"):
        execute_tool("nonexistent_tool")


def test_mcp_execute_tool_rejects_unexpected_arguments_for_validated_tools():
    res = execute_tool("get_battery_status", arguments={"extra_param": 1234})
    assert res["status"] == "invalid_argument"
    assert "Unexpected argument" in res["error"]


def test_mcp_tools_use_standard_source_envelope():
    result = execute_tool("get_system_overview")
    assert result["status"] == "success"
    assert result["data"]["system_name"] == "Adaptive Energy Brain"
    assert result["source"]
    assert result["synthetic"] is True


def test_official_mcp_dispatch_returns_the_standard_envelope():
    registered = asyncio.run(mcp_module.mcp_server.list_tools())
    assert {tool.name for tool in registered} == set(READ_ONLY_TOOLS)
    response = asyncio.run(mcp_module.mcp_server.call_tool("get_system_overview", {}))
    result = response.structured_content["result"]
    assert set(result) == {"status", "data", "source", "synthetic"}
    assert result["status"] == "success"
    assert result["synthetic"] is True


def test_energy_status_uses_latest_selected_research_record(monkeypatch):
    monkeypatch.setattr(
        mcp_module.DATA_SOURCE,
        "get_hourly_records",
        lambda controller_id, partition: [
            {"timestamp_utc": "2026-01-01T01:00:00Z", "solar_available_kw": 10, "wind_available_kw": 4, "campus_demand_kw": 80, "battery_soc_after": 0.51},
            {"timestamp_utc": "2026-01-01T02:00:00Z", "solar_available_kw": 12, "wind_available_kw": 5, "campus_demand_kw": 90, "battery_soc_after": 0.52},
        ],
    )
    result = get_energy_status(partition="test", controller_id="zero_action")
    assert result["status"] == "success"
    assert result["data"] == {
        "timestamp_utc": "2026-01-01T02:00:00Z",
        "solar_generation_kw": 12,
        "wind_generation_kw": 5,
        "generation_kw": 17,
        "demand_kw": 90,
        "battery_soc": 0.52,
    }
    assert result["synthetic"] is True


def test_energy_status_missing_artifact_and_invalid_selection(monkeypatch):
    monkeypatch.setattr(mcp_module.DATA_SOURCE, "get_hourly_records", lambda *args, **kwargs: None)
    missing = get_energy_status()
    invalid = get_energy_status(partition="train")
    assert missing["status"] == "unavailable"
    assert missing["data"] is None
    assert invalid["status"] == "invalid_argument"


def test_energy_status_reads_an_explicit_uploaded_dataset(monkeypatch):
    monkeypatch.setattr(mcp_module.USER_DATASETS, "analysis", lambda dataset_id: {
        "records": [
            {"timestamp": "2026-01-01T00:00:00Z", "solar_kw": 5, "wind_kw": 2, "demand_kw": 50, "battery_soc": 0.4},
            {"timestamp": "2026-01-01T01:00:00Z", "solar_kw": 7, "wind_kw": 3, "demand_kw": 55, "battery_soc": 0.45},
        ],
    })
    result = get_energy_status(dataset_id="a" * 32)
    assert result["status"] == "success"
    assert result["data"]["timestamp_utc"] == "2026-01-01T01:00:00Z"
    assert result["data"]["generation_kw"] == 10
    assert result["data"]["demand_kw"] == 55
    assert result["data"]["battery_soc"] == 0.45
    assert result["synthetic"] is False


def test_forecast_missing_artifacts_returns_only_documented_metrics(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_module, "ROOT", tmp_path)
    result = get_forecast(horizon_hours=6)
    assert result["status"] == "partial"
    assert result["data"]["forecasts"] is None
    assert result["data"]["metrics"]["aggregate_metrics_kw"]["gnn_transformer"]["rmse"] == 17.2082
    assert result["data"]["metrics"]["aggregate_metrics_kw"]["seasonal_persistence"]["rmse"] == 16.2025
    assert result["synthetic"] is True
    assert get_forecast(horizon_hours=0)["status"] == "invalid_argument"


def test_forecast_loads_saved_arrays_at_latest_issue_time(monkeypatch, tmp_path):
    import numpy as np

    root = tmp_path / "results" / "forecasting"
    root.mkdir(parents=True)
    monkeypatch.setattr(mcp_module, "ROOT", tmp_path)
    graph_nodes = ["B01", "B02", "B03", "B04", "B05", "PV01", "W01", "BUS01"]
    targets = graph_nodes[:-1]
    (root / "evaluation.json").write_text(json.dumps({
        "dataset": {
            "synthetic": True,
            "graph_node_order": graph_nodes,
            "targets": [{"name": name} for name in targets],
        },
        "evaluation": {"metrics": {"gnn_transformer": {"mae_kw": 1.0}}},
    }), encoding="utf-8")
    predictions = np.ones((2, 3, 8, 1), dtype=np.float32)
    np.savez_compressed(
        root / "predictions.npz",
        issue_times_utc=np.asarray(["2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z"]),
        target_timestamps_utc=np.asarray([
            ["2026-01-01T01:00:00Z", "2026-01-01T02:00:00Z", "2026-01-01T03:00:00Z"],
            ["2026-01-01T02:00:00Z", "2026-01-01T03:00:00Z", "2026-01-01T04:00:00Z"],
        ]),
        predictions_gnn_transformer=predictions,
        predictions_seasonal_persistence=predictions * 2,
    )
    result = get_forecast(horizon_hours=2)
    assert result["status"] == "success"
    assert result["data"]["issue_time_utc"] == "2026-01-01T01:00:00Z"
    assert result["data"]["target_timestamps_utc"] == ["2026-01-01T02:00:00Z", "2026-01-01T03:00:00Z"]
    assert result["data"]["forecasts"]["gnn_transformer"]["node_order"] == targets
    assert result["data"]["forecasts"]["gnn_transformer"]["values_kw"] == [[1.0] * 7] * 2
    assert result["data"]["forecasts"]["seasonal_persistence"]["values_kw"] == [[2.0] * 7] * 2


def test_run_simulation_writes_retrievable_synthetic_result_only(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_module, "AGENT_RUNS_DIR", tmp_path / "agent_runs")
    result = run_simulation(controller="zero_action", scenario="synthetic", hours=2)
    assert result["status"] == "success"
    assert result["synthetic"] is True
    run_id = result["data"]["run_id"]
    saved_files = list((tmp_path / "agent_runs").iterdir())
    assert [item.name for item in saved_files] == [f"{run_id}.json"]
    saved = json.loads(saved_files[0].read_text(encoding="utf-8"))
    assert saved["hours_completed"] == 2
    assert saved["source"] == "synthetic scenario"
    assert saved["constraint_violations"] == 0
    retrieved = get_simulation_results(run_id)
    assert retrieved["status"] == "success"
    assert retrieved["data"]["run_id"] == run_id


def test_run_simulation_never_overwrites_a_prior_run(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setattr(mcp_module, "AGENT_RUNS_DIR", tmp_path / "agent_runs")
    monkeypatch.setattr(mcp_module.uuid, "uuid4", lambda: SimpleNamespace(hex="b" * 32))
    first = run_simulation(hours=1)
    result_path = tmp_path / "agent_runs" / (("b" * 32) + ".json")
    before = result_path.read_text(encoding="utf-8")
    second = run_simulation(hours=1)
    assert first["status"] == "success"
    assert second["status"] == "error"
    assert result_path.read_text(encoding="utf-8") == before


def test_run_simulation_timeout_leaves_no_result(monkeypatch, tmp_path):
    values = iter([0.0, 100.0])
    monkeypatch.setattr(mcp_module, "AGENT_RUNS_DIR", tmp_path / "agent_runs")
    monkeypatch.setattr(mcp_module.time, "monotonic", lambda: next(values))
    result = run_simulation(hours=1, timeout_seconds=1)
    assert result["status"] == "timeout"
    assert not (tmp_path / "agent_runs").exists()


@pytest.mark.parametrize(
    ("arguments", "expected_status"),
    [
        ({"hours": 0}, "invalid_argument"),
        ({"hours": 169}, "invalid_argument"),
        ({"hours": True}, "invalid_argument"),
        ({"scenario": "live"}, "invalid_argument"),
        ({"controller": "mpc_gnn_transformer"}, "invalid_argument"),
        ({"timeout_seconds": 0}, "invalid_argument"),
        ({"extra": 1}, "invalid_argument"),
    ],
)
def test_run_simulation_rejects_invalid_or_unavailable_arguments(arguments, expected_status):
    result = execute_tool("run_simulation", arguments)
    assert result["status"] == expected_status
    assert result["error"]
    if "controller" in arguments:
        assert all(
            name in result["error"]
            for name in (
                "battery_preserving",
                "price_aware_continuous",
                "price_aware_discrete",
                "self_consumption",
                "zero_action",
            )
        )
        assert "Do not retry with other controller names" in result["error"]


def test_test_partition_simulation_fails_clearly_without_artifacts(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_module, "ROOT", tmp_path)
    monkeypatch.setattr(mcp_module, "AGENT_RUNS_DIR", tmp_path / "agent_runs")
    result = run_simulation(scenario="test", hours=1)
    assert result["status"] == "error"
    assert "test split artifacts are not available" in result["error"]
    assert not (tmp_path / "agent_runs").exists()


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_energy_status", {"partition": "train"}),
        ("get_simulation_results", {"run_id": "../outside"}),
        ("get_battery_status", {"run_id": "bad-id"}),
        ("get_risk_metrics", {"unsupported": True}),
    ],
)
def test_new_tools_reject_invalid_arguments(name, arguments):
    result = execute_tool(name, arguments)
    assert result["status"] == "invalid_argument"
    assert result["error"]


def test_battery_status_uses_run_soc_and_throughput_degradation(monkeypatch):
    monkeypatch.setattr(
        mcp_module,
        "get_energy_status",
        lambda **kwargs: {"status": "unavailable", "data": None, "source": "fixture", "synthetic": True},
    )
    monkeypatch.setattr(
        mcp_module,
        "get_simulation_results",
        lambda run_id: {
            "status": "success",
            "source": "fixture run",
            "synthetic": True,
            "data": {
                "terminal_soc": 0.63,
                "cumulative_metrics": {
                    "battery_throughput_kwh": 100,
                    "battery_degradation_cost": 2,
                },
            },
        },
    )
    result = get_battery_status(run_id="a" * 32)
    assert result["status"] == "success"
    assert result["data"]["battery_soc"] == 0.63
    assert result["data"]["degradation"]["throughput_kwh"] == 100
    assert result["data"]["degradation"]["estimated_cost"] == 2
    assert result["source"] == "simulation run " + "a" * 32


def test_risk_metrics_combine_cvar_dro_and_constraint_violations(monkeypatch):
    monkeypatch.setattr(mcp_module, "get_risk_results", lambda: {"conditions": {"normal": {}}})
    monkeypatch.setattr(mcp_module, "get_dro_results", lambda: {"conditions": {"normal": {}}})
    monkeypatch.setattr(
        mcp_module.DATA_SOURCE,
        "get_adaptive_trajectory",
        lambda: [{"physical_violations": 0}, {"physical_violations": 2}],
    )
    result = get_risk_metrics()
    assert result["status"] == "success"
    assert result["data"]["constraint_violations"] == 2
    assert result["data"]["cvar"]["conditions"]
    assert result["data"]["dro"]["conditions"]


def test_risk_metrics_uses_published_constraints_when_artifacts_are_missing(monkeypatch):
    monkeypatch.setattr(mcp_module, "get_risk_results", lambda: {"status": "unavailable"})
    monkeypatch.setattr(mcp_module, "get_dro_results", lambda: {"status": "unavailable"})
    monkeypatch.setattr(mcp_module.DATA_SOURCE, "get_adaptive_trajectory", lambda: [])
    result = get_risk_metrics()
    assert result["status"] == "partial"
    assert result["data"]["constraint_violations"] == 0


def test_risk_results_use_published_peak_metrics_without_artifacts(monkeypatch):
    monkeypatch.setattr(mcp_module.DATA_SOURCE, "get_cvar_results", lambda: {})
    monkeypatch.setattr(mcp_module.DATA_SOURCE, "get_cvar_tradeoff", lambda: [])
    result = get_risk_results()
    assert result["status"] == "partial"
    assert result["results"]["peak_purchase_reduction_pct"] == 30.5


def test_mcp_cli_supports_stdio_and_streamable_http_without_binding_ports(monkeypatch):
    calls = []

    async def fake_stdio():
        calls.append(("stdio", None))

    async def fake_http(*, host, port):
        calls.append((host, port))

    monkeypatch.setattr(mcp_module.mcp_server, "run_stdio_async", fake_stdio)
    mcp_module.main([])
    monkeypatch.setattr(mcp_module.mcp_server, "run_streamable_http_async", fake_http)
    mcp_module.main(["--transport", "streamable-http", "--port", "8765"])
    assert calls == [("stdio", None), ("127.0.0.1", 8765)]
