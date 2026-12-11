from datetime import datetime
from zoneinfo import ZoneInfo

from src.dashboard import api
from src.simulation.config import load_simulation_config


class EmptyArtifacts:
    def get_test_benchmark(self):
        return {}

    def get_registry(self):
        return {}

    def get_cvar_results(self):
        return {}

    def get_adaptive_trajectory(self):
        return []


def test_dashboard_overview_uses_published_study_results_when_artifacts_are_missing(monkeypatch):
    monkeypatch.setattr(api, "DATA_SOURCE", EmptyArtifacts())
    handler = api.APIRequestHandler.__new__(api.APIRequestHandler)
    responses = []
    handler.send_json = responses.append

    handler.handle_overview()

    result = responses[0]
    kpis = result["dashboard_kpis"]
    battery = load_simulation_config().battery
    assert kpis["lowest_deployable_net_cost_usd"] == 36532.73
    assert kpis["lowest_deployable_savings_usd"] == 5.18
    assert kpis["savings_comparison"] == "seasonal persistence"
    assert kpis["published_study_fallback"] is True
    assert kpis["cvar_peak_purchase_reduction_pct"] == 30.5
    assert kpis["adaptive_selector_constraint_violations"] == 0
    assert kpis["battery_capacity_kwh"] == battery.capacity_kwh
    assert kpis["battery_charge_limit_kw"] == battery.charge_limit_kw
    assert kpis["battery_discharge_limit_kw"] == battery.discharge_limit_kw


def test_dashboard_overview_uses_saved_deployable_cost_not_oracle(monkeypatch):
    class Artifacts(EmptyArtifacts):
        def get_test_benchmark(self):
            return {
                "results": {
                    "controller": {"metrics": {"inventory_adjusted_cost_usd": 123.45}},
                    "oracle": {"metrics": {"inventory_adjusted_cost_usd": 1.0}},
                }
            }

        def get_registry(self):
            return {
                "controller": {
                    "causality": "strictly_causal",
                    "benchmark_status": "primary_benchmark",
                    "display_name": "Causal controller",
                },
                "oracle": {
                    "causality": "noncausal_lookahead",
                    "benchmark_status": "primary_benchmark",
                    "display_name": "Oracle",
                },
            }

    monkeypatch.setattr(api, "DATA_SOURCE", Artifacts())
    handler = api.APIRequestHandler.__new__(api.APIRequestHandler)
    responses = []
    handler.send_json = responses.append

    handler.handle_overview()

    assert responses[0]["dashboard_kpis"]["lowest_deployable_net_cost_usd"] == 123.45
    assert responses[0]["dashboard_kpis"]["lowest_deployable_controller"] == "Causal controller"


def test_dashboard_timeseries_uses_simulator_backed_synthetic_day_when_artifacts_are_missing(monkeypatch):
    monkeypatch.setattr(api.DATA_SOURCE, "get_hourly_records", lambda *args, **kwargs: None)
    handler = api.APIRequestHandler.__new__(api.APIRequestHandler)
    responses = []
    handler.send_json = responses.append

    handler.handle_energy_timeseries({"limit": ["24"], "start": ["0"], "downsample": ["1"]})

    result = responses[0]
    assert result["synthetic"] is True
    assert result["source"] == "src/data/synthetic.py through MicrogridEnvironment"
    assert len(result["data"]) == 24
    assert result["local_timezone"] == "Asia/Dhaka"
    assert all(
        row["timestamp"] and row["demand_kw"] >= 0 and row["solar_kw"] >= 0
        and row["grid_import_kw"] >= 0 and 0 <= row["battery_soc"] <= 1
        for row in result["data"]
    )
    assert result["grid_emissions"]["estimated_emissions_kg_co2e"] >= 0
    assert "not real-time" in result["grid_emissions"]["label"]
    peak = max(result["data"], key=lambda row: row["solar_kw"])
    peak_time = datetime.fromisoformat(peak["timestamp"].replace("Z", "+00:00"))
    assert 11 <= peak_time.astimezone(ZoneInfo(result["local_timezone"])).hour <= 14


def test_research_results_expose_full_cited_published_summary(monkeypatch):
    from src.published_study import load_published_study_summary

    handler = api.APIRequestHandler.__new__(api.APIRequestHandler)
    responses = []
    handler.send_json = responses.append

    handler.handle_research_results()

    result = responses[0]
    assert result["published_study_summary"] == load_published_study_summary()
    assert result["synthetic"] is True
    assert result["published_study_summary"]["forecast"]["gnn_transformer_rmse_kw"]["source"].startswith(
        "docs/part5_completion_report.md#"
    )
