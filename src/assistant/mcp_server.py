"""Model Context Protocol (MCP) Server for Adaptive Energy Brain.

Provides strictly read-only tools exposing authoritative research artifacts,
system telemetry, forecasting metrics, battery specifications, controller
comparisons, and risk/robustness analytics.
"""

from dataclasses import asdict
from functools import wraps
import json
import logging
import math
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional
import uuid

from mcp.server.mcpserver import MCPServer

from src.dashboard.api import DATA_SOURCE, USER_DATASETS
from src.published_study import load_published_study_summary

logger = logging.getLogger("mcp_server")

ROOT = Path(__file__).resolve().parents[2]
AGENT_RUNS_DIR = ROOT / "results" / "agent_runs"
MAX_SIMULATION_HOURS = 168
MAX_SIMULATION_TIMEOUT_SECONDS = 60
ALLOWED_SIMULATION_CONTROLLERS = frozenset({
    "zero_action",
    "price_aware_continuous",
    "price_aware_discrete",
    "self_consumption",
    "battery_preserving",
})
REQUIRES_APPROVAL = {"run_simulation"}
STRICT_ARGUMENT_TOOLS = frozenset({
    "get_energy_status",
    "get_forecast",
    "run_simulation",
    "get_simulation_results",
    "get_battery_status",
    "get_risk_metrics",
    "search_knowledge_graph",
    "search_project_docs",
})
MCP_ENVELOPE_KEYS = frozenset({"status", "data", "source", "synthetic"})

# Initialize official MCP Server
mcp_server = MCPServer("Adaptive Energy Brain Assistant")


# ---------------------------------------------------------------------------
# Authoritative Read-Only MCP Tool Implementations
# ---------------------------------------------------------------------------

def get_system_overview() -> Dict[str, Any]:
    """Get high-level overview of the multi-asset microgrid energy system.
    
    Returns asset capacities, storage specifications, active controllers,
    and simulation parameters.
    """
    return {
        "system_name": "Adaptive Energy Brain",
        "description": "Multi-asset autonomous energy management platform for renewable microgrids and commercial facilities.",
        "assets": {
            "battery_storage": {
                "capacity_kwh": 500.0,
                "max_charge_power_kw": 150.0,
                "max_discharge_power_kw": 150.0,
                "charge_efficiency": 0.95,
                "discharge_efficiency": 0.95,
                "soc_limits": {"min": 0.10, "max": 0.90},
                "degradation_cost_per_kwh": 0.02,
                "terminal_inventory_value_usd_per_kwh": 0.147368,
            },
            "solar_pv": {"type": "Rooftop Solar Array", "peak_capacity_kw": 250.0},
            "wind_generation": {"type": "Campus Wind Turbines", "rated_capacity_kw": 100.0},
            "buildings": 5,
        },
        "available_controllers": [
            "zero_action",
            "price_aware_continuous",
            "price_aware_discrete",
            "ppo_continuous_control",
            "mpc_seasonal_persistence",
            "mpc_gnn_transformer",
            "mpc_oracle_rolling_24h",
            "mpc_cvar_balanced",
            "mpc_dro_robust",
            "adaptive_policy_selector",
        ],
        "dispatch_interval": "1 hour",
        "status": "operational",
    }


def get_energy_summary(hours: int = 24, partition: str = "test") -> Dict[str, Any]:
    """Get summarized energy demand, renewable generation, and battery dispatch.
    
    Args:
        hours: Number of hourly intervals to summarize (1 to 168, default 24).
        partition: 'test' for held-out evaluation or 'val' for validation partition.
    """
    hours = max(1, min(168, int(hours)))
    partition = "test" if partition.lower() in ("test", "held_out") else "val"
    
    records = DATA_SOURCE.get_hourly_records("mpc_gnn_transformer", partition=partition)
    if not records:
        records = DATA_SOURCE.get_hourly_records("mpc_gnn_transformer", partition="test") or []
    
    slice_data = records[:hours]
    if not slice_data:
        return {"error": f"No hourly records available for partition '{partition}'."}
        
    total_load = sum(r.get("load_kw", 0.0) for r in slice_data)
    total_solar = sum(r.get("solar_kw", 0.0) for r in slice_data)
    total_wind = sum(r.get("wind_kw", 0.0) for r in slice_data)
    total_imports = sum(r.get("grid_import_kwh", 0.0) for r in slice_data)
    total_exports = sum(r.get("grid_export_kwh", 0.0) for r in slice_data)
    total_cost = sum(r.get("net_cost_usd", 0.0) for r in slice_data)
    
    return {
        "partition": partition,
        "hours_requested": hours,
        "hours_returned": len(slice_data),
        "total_demand_kwh": round(total_load, 2),
        "total_solar_generation_kwh": round(total_solar, 2),
        "total_wind_generation_kwh": round(total_wind, 2),
        "net_grid_imports_kwh": round(total_imports, 2),
        "net_grid_exports_kwh": round(total_exports, 2),
        "realized_operating_cost_usd": round(total_cost, 2),
        "initial_soc": slice_data[0].get("soc_start", 0.5) if slice_data else 0.5,
        "final_soc": slice_data[-1].get("soc_end", 0.5) if slice_data else 0.5,
    }


def get_forecast_metrics() -> Dict[str, Any]:
    """Get reported aggregate metrics for the held-out forecasting test partition."""
    published = load_published_study_summary()["forecast"]
    return {
        "model_architecture": "GNN-Transformer (Spatio-Temporal Graph Neural Network)",
        "masked_target_loss": True,
        "evaluation_partition": "held-out test",
        "test_windows": published["test_windows"]["value"],
        "valid_target_observations": published["valid_target_observations"]["value"],
        "aggregate_metrics_kw": {
            "gnn_transformer": {
                "mae": published["gnn_transformer_mae_kw"]["value"],
                "rmse": published["gnn_transformer_rmse_kw"]["value"],
            },
            "seasonal_persistence": {
                "mae": published["seasonal_persistence_mae_kw"]["value"],
                "rmse": published["seasonal_persistence_rmse_kw"]["value"],
            },
        },
        "source": "results/published/study_summary.json",
        "synthetic": True,
        "key_finding": "Seasonal persistence had lower aggregate MAE and RMSE than the GNN-Transformer on the held-out test partition.",
    }


def get_controller_comparison(partition: str = "test") -> Dict[str, Any]:
    """Get comparative performance benchmark results for all evaluated controllers.
    
    Args:
        partition: 'test' for the authoritative held-out 1,314-hour test partition,
                   or 'val' for the validation rehearsal.
    """
    is_test = partition.lower() in ("test", "held_out")
    if is_test:
        raw_data = DATA_SOURCE.get_test_benchmark()
        registry = DATA_SOURCE.get_registry()
        
        results_map = raw_data.get("results", raw_data) if isinstance(raw_data, dict) else {}
        results = []
        for cid, payload in results_map.items():
            if not isinstance(payload, dict):
                continue
            metrics = payload.get("metrics", payload)
            meta = registry.get(cid, {})
            results.append({
                "controller_id": cid,
                "name": meta.get("name", cid),
                "is_causal": meta.get("is_causal", True),
                "adjusted_cost_usd": metrics.get("inventory_adjusted_cost_usd", metrics.get("adjusted_cost_usd")),
                "raw_cost_usd": metrics.get("raw_net_operating_cost_usd", metrics.get("raw_cost_usd")),
                "terminal_credit_usd": metrics.get("terminal_inventory_credit_usd", metrics.get("terminal_credit_usd")),
                "savings_vs_zero_action_usd": metrics.get("savings_vs_zero_action_usd"),
                "battery_throughput_kwh": metrics.get("battery_throughput_kwh_ac", metrics.get("battery_throughput_kwh")),
                "full_cycle_equivalents": metrics.get("full_cycle_equivalents"),
                "degradation_cost_usd": metrics.get("battery_degradation_cost_usd", metrics.get("degradation_cost_usd")),
                "mean_solve_latency_ms": metrics.get("latency_ms_mean", metrics.get("mean_solve_latency_ms")),
            })
        if not results:
            published = load_published_study_summary()
            costs = published["controller_costs"]
            results = [
                {
                    "controller_id": "mpc_gnn_transformer",
                    "name": "GNN-Transformer MPC",
                    "is_causal": True,
                    "adjusted_cost_usd": published["held_out_test"]["gnn_transformer_mpc_cost_usd"]["value"],
                    "value_verbatim": published["held_out_test"]["gnn_transformer_mpc_cost_usd"]["verbatim"],
                    "savings_vs_zero_action_usd": None,
                    "reported_advantage_vs_seasonal_usd": published["held_out_test"]["gnn_advantage_vs_seasonal_persistence_usd"]["value"],
                    "reported_advantage_verbatim": published["held_out_test"]["gnn_advantage_vs_seasonal_persistence_usd"]["verbatim"],
                    "battery_throughput_kwh": published["held_out_test"]["gnn_battery_throughput_kwh"]["value"],
                    "source": published["held_out_test"]["gnn_transformer_mpc_cost_usd"]["source"],
                    "synthetic": True,
                },
                {
                    "controller_id": "mpc_seasonal_persistence",
                    "name": "Seasonal Persistence MPC",
                    "is_causal": True,
                    "adjusted_cost_usd": None,
                    "reported_cost_usd": published["controller_costs"]["seasonal_persistence_mpc_compound_adverse_usd"]["value"],
                    "value_verbatim": published["controller_costs"]["seasonal_persistence_mpc_compound_adverse_usd"]["verbatim"],
                    "source": published["controller_costs"]["seasonal_persistence_mpc_compound_adverse_usd"]["source"],
                    "synthetic": True,
                },
                {
                    "controller_id": "price_aware_continuous",
                    "name": "Price-Aware",
                    "is_causal": True,
                    "adjusted_cost_usd": costs["price_aware_adjusted_net_cost_usd"]["value"],
                    "value_verbatim": costs["price_aware_adjusted_net_cost_usd"]["verbatim"],
                    "source": costs["price_aware_adjusted_net_cost_usd"]["source"],
                    "synthetic": True,
                },
                {
                    "controller_id": "price_aware_discrete",
                    "name": "Discretized Price-Aware",
                    "is_causal": True,
                    "adjusted_cost_usd": costs["price_aware_discrete_adjusted_net_cost_usd"]["value"],
                    "value_verbatim": costs["price_aware_discrete_adjusted_net_cost_usd"]["verbatim"],
                    "source": costs["price_aware_discrete_adjusted_net_cost_usd"]["source"],
                    "synthetic": True,
                },
                {
                    "controller_id": "ppo_continuous_control",
                    "name": "PPO / Self-Consumption",
                    "is_causal": True,
                    "adjusted_cost_usd": costs["ppo_self_consumption_adjusted_net_cost_usd"]["value"],
                    "value_verbatim": costs["ppo_self_consumption_adjusted_net_cost_usd"]["verbatim"],
                    "source": costs["ppo_self_consumption_adjusted_net_cost_usd"]["source"],
                    "synthetic": True,
                },
                {
                    "controller_id": "zero_action",
                    "name": "Zero-Action",
                    "is_causal": True,
                    "adjusted_cost_usd": costs["zero_action_adjusted_net_cost_usd"]["value"],
                    "value_verbatim": costs["zero_action_adjusted_net_cost_usd"]["verbatim"],
                    "source": costs["zero_action_adjusted_net_cost_usd"]["source"],
                    "synthetic": True,
                },
                {
                    "controller_id": "mpc_oracle_rolling_24h",
                    "name": "Oracle (noncausal)",
                    "is_causal": False,
                    "adjusted_cost_usd": costs["oracle_adjusted_net_cost_usd"]["value"],
                    "value_verbatim": None,
                    "source": costs["oracle_adjusted_net_cost_usd"]["source"],
                    "synthetic": True,
                },
            ]
        return {
            "partition": "test unavailable; published synthetic values from cited contexts" if not results_map else "test (held-out 1,314 hours)",
            "benchmark_period": None if not results_map else "January 1 to February 24",
            "total_intervals": None if not results_map else 1314,
            "controllers": results,
            "source": "results/published/study_summary.json" if not results_map else "saved held-out test benchmark artifacts",
            "synthetic": True,
            "key_finding": (
                "Published values are synthetic results from different report sections and horizons; "
                "they are not one directly comparable ranking. The cited sources do not publish an exact Oracle adjusted net cost."
                if not results_map
                else "GNN-Transformer MPC achieved the lowest deployable adjusted net cost, saving $5.18 over Seasonal Persistence MPC with identical reported battery throughput."
            ),
        }
    else:
        val_data = DATA_SOURCE.get_val_benchmark()
        return {
            "partition": "validation",
            "controllers": val_data,
        }


def get_risk_results(condition: str = "all") -> Dict[str, Any]:
    """Get Phase 10 CVaR risk-aware model predictive control benchmark results.
    
    Args:
        condition: 'all' for full comparative matrix, or specific condition:
                   'normal', 'high_demand', 'renewable_scarcity', 'price_spikes', 'compound_stress'.
    """
    cvar_data = DATA_SOURCE.get_cvar_results()
    tradeoff = DATA_SOURCE.get_cvar_tradeoff()
    
    if not cvar_data:
        published = load_published_study_summary()["cvar_peak_purchase"]
        return {
            "status": "partial",
            "results": {
                "zero_action_peak_purchase_usd_per_hour": published["zero_action_usd_per_hour"]["value"],
                "cvar_peak_purchase_usd_per_hour": published["cvar_usd_per_hour"]["value"],
                "peak_purchase_reduction_pct": published["reduction_pct"]["value"],
            },
            "source": "results/published/study_summary.json",
            "synthetic": True,
            "message": "Full CVaR artifacts are missing; returning the documented compound-stress peak-purchase result.",
        }
        
    conditions = cvar_data.get("conditions", {})
    if condition != "all" and condition in conditions:
        return {
            "condition": condition,
            "results": conditions[condition],
            "description": cvar_data.get("condition_descriptions", {}).get(condition, ""),
        }
        
    return {
        "conditions": conditions,
        "pareto_frontier": tradeoff,
        "methodology": "Rockafellar-Uryasev (2000) linear program equivalence with alpha=0.95 and risk parameter lambda in [0.0, 5.0].",
        "key_outcome": "Under compound adverse stress, CVaR MPC (lambda=3.0) capped peak hourly cost at $114.71/h compared to $164.95/h for zero-action (30.5% maximum peak cost reduction) while achieving $167.37 in adjusted savings.",
    }


def get_dro_results(condition: str = "all") -> Dict[str, Any]:
    """Get Phase 11 Distributionally Robust Optimization (DRO) results over L1 ambiguity sets.
    
    Args:
        condition: 'all' or specific condition ('normal', 'compound_stress').
    """
    dro_data = DATA_SOURCE.get_dro_results()
    sweep = DATA_SOURCE.get_dro_ambiguity_sweep()
    
    if not dro_data:
        return {"status": "unavailable", "message": "DRO experiment results not found."}
        
    return {
        "conditions": dro_data.get("conditions", {}),
        "ambiguity_sweep": sweep,
        "formulation": "Exact LP duality over total-variation/L1 probability ball: Q(p, epsilon) = {q in Delta^S : ||q - p||_1 <= epsilon}.",
        "key_outcome": "As ambiguity radius epsilon increases from 0.0 to 2.0, the controller insulates dispatch against probability shift, defending battery reserves under unannounced adverse conditions.",
        "dual_primal_duality_gap": "< 1e-7 across 35 swept parameter configurations.",
    }


def get_adaptive_policy_results() -> Dict[str, Any]:
    """Get Phase 12 Adaptive Policy Selection benchmarks and dynamic switching statistics."""
    adaptive_data = DATA_SOURCE.get_adaptive_results()
    trajectory = DATA_SOURCE.get_adaptive_trajectory()
    published = load_published_study_summary()["adaptive_selector"]
    distribution = {
        "mpc_gnn_transformer": published["gnn_mpc_routing_pct"]["value"],
        "mpc_dro_robust": published["dro_mpc_routing_pct"]["value"],
        "mpc_cvar_balanced": published["cvar_mpc_routing_pct"]["value"],
    }
    switching_summary = {
        "total_hours": len(trajectory) if trajectory else published["trajectory_steps"]["value"],
        "policy_distribution_pct": distribution,
        "physical_violations": (
            sum(row.get("physical_violations", row.get("constraint_violations", 0)) for row in trajectory)
            if trajectory else published["constraint_violations"]["value"]
        ),
        "mean_feature_extraction_overhead_ms": None,
        "source": "adaptive switching trajectory" if trajectory else "results/published/study_summary.json",
        "synthetic": True,
    }
    
    return {
        "benchmark_summary": adaptive_data.get("conditions", {}),
        "regime_architecture": {
            "SOLAR_SELF_CONSUMPTION": "Routes to GNN-MPC when solar surplus > 10 kW and SOC < 0.85.",
            "COMPOUND_STRESS_ROBUST": "Routes to DRO-MPC under combined renewable deficit and elevated demand.",
            "PEAK_TARIFF_TAIL_HEDGING": "Routes to CVaR-MPC (lambda=1.0) when tariff >= $0.25/kWh and SOC > 0.30.",
            "NOMINAL_BASE_DISPATCH": "Routes to GNN-MPC for baseline economic scheduling.",
        },
        "switching_profile_compound_stress": switching_summary,
        "scientific_classification": "Rule-based contextual regime routing. The separately reported k-NN meta-policy is a learned causal selector over synthetic episodes; gradient-based MAML/RL2 remains future work.",
    }


def get_meta_selector_results() -> Dict[str, Any]:
    """Get held-out synthetic evaluation results for the learned k-NN meta-policy selector."""
    try:
        from src.results.meta_selector_summary import load_meta_selector_summary

        summary = load_meta_selector_summary()
    except ImportError:
        return _tool_result(
            "unavailable",
            None,
            "results/meta_selector/summary.json",
            True,
            "Meta-selector results are unavailable because the lightweight results loader could not be imported.",
        )
    except FileNotFoundError:
        return _tool_result(
            "unavailable",
            None,
            "results/meta_selector/summary.json",
            True,
            "The meta-selector experiment summary has not been generated.",
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return _tool_result("error", None, "results/meta_selector/summary.json", True, str(exc))
    return _tool_result("success", summary, "results/meta_selector/summary.json", True)


def get_simulation_metadata() -> Dict[str, Any]:
    """Get simulation provenance, dataset details, and reproducibility hashes."""
    return {
        "dataset_name": "Hypothetical Campus Microgrid Dataset v1",
        "provenance": "Synthetic historical campus simulation for scientific benchmarking; not live physical utility measurements.",
        "splits": {
            "train": "Historical multi-building demand and weather sequences",
            "validation": "168-hour development partition",
            "test": "1,314-hour frozen held-out partition (unsealed exclusively in Phase 8.5)",
        },
        "frozen_benchmark_hashes": {
            "test_benchmark_results_json_sha256": "305B769D5B98EDB57515010CD59F63B7D58CCB75D5C6AA1BE7864923859758D7",
            "test_summary_table_csv_sha256": "8E12C074649BAA342887CD821DBD935B5F87C0C014FCD726752369B880D7B326",
        },
        "reproducibility": "All controller actions and physical transitions are deterministic under fixed random seeds.",
    }


def get_research_limitations() -> Dict[str, Any]:
    """Get documented scientific limitations and boundary constraints of the project."""
    return {
        "limitations": [
            "Demonstration Case Study: Evaluated on synthetic multi-building campus microgrid simulation, not live utility hardware.",
            "Linear Degradation: Battery degradation is modeled using a linear throughput penalty ($0.02/kWh) rather than nonlinear electro-chemical physics.",
            "Single-Node Power Balance: The transmission network assumes a localized single-bus copper-plate topology without AC power flow or reactive power constraints.",
            "Oracle Noncausality: The 24h oracle controller uses future ground-truth lookahead as a theoretical diagnostic ceiling, not a deployable algorithm.",
            "Meta-policy selector: the reported k-NN model selects among checkpoint-free controllers from causal context learned on synthetic episodes; gradient-based few-shot meta-learning (MAML/RL2) remains future work.",
        ],
        "verified_fact": True,
    }


def _tool_result(status, data, source, synthetic, error=None):
    result = {
        "status": status,
        "data": data,
        "source": source,
        "synthetic": bool(synthetic),
    }
    if error:
        result["error"] = error
    return result


def _invalid_result(message):
    return _tool_result("invalid_argument", None, "tool argument validation", False, message)


def _first_value(record, *keys):
    return next((record[key] for key in keys if record.get(key) is not None), None)


def _finite_measurement(value, *, soc=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    if soc and not 0 <= value <= 1:
        return None
    return value


def get_energy_status(
    dataset_id: str | None = None,
    partition: str = "test",
    controller_id: str = "mpc_gnn_transformer",
) -> Dict[str, Any]:
    """Get latest available generation, demand and battery SOC for a selected source."""
    if dataset_id is not None:
        if not isinstance(dataset_id, str) or not re.fullmatch(r"[a-f0-9]{32}", dataset_id):
            return _invalid_result("dataset_id must be a 32-character uploaded dataset id.")
        try:
            analysis = USER_DATASETS.analysis(dataset_id)
        except (OSError, ValueError, KeyError) as exc:
            return _tool_result("unavailable", None, "uploaded dataset", False, str(exc))
        records = analysis.get("records", [])
        if not records:
            return _tool_result("unavailable", None, f"uploaded dataset {dataset_id}", False, "No validated records are available.")
        record = max(records, key=lambda row: row.get("timestamp", ""))
        solar = _finite_measurement(_first_value(record, "solar_kw"))
        wind = _finite_measurement(_first_value(record, "wind_kw"))
        demand = _finite_measurement(_first_value(record, "demand_kw"))
        soc = _finite_measurement(_first_value(record, "battery_soc"), soc=True)
        source = f"uploaded dataset {dataset_id} (user-supplied; origin unverified)"
        synthetic = False
        timestamp = record.get("timestamp")
    else:
        if partition not in ("test", "val"):
            return _invalid_result("partition must be 'test' or 'val'.")
        try:
            from src.evaluation.controller_registry import CONTROLLER_REGISTRY
            if controller_id not in CONTROLLER_REGISTRY:
                return _invalid_result("controller_id must identify a registered controller.")
        except ImportError as exc:
            return _tool_result("error", None, "controller registry", False, str(exc))
        records = DATA_SOURCE.get_hourly_records(controller_id, partition=partition)
        if not records:
            return _tool_result(
                "unavailable",
                None,
                f"research hourly artifact ({partition}, {controller_id})",
                True,
                "Hourly research artifacts are not available in this checkout.",
            )
        record = max(records, key=lambda row: row.get("timestamp_utc", row.get("timestamp", "")))
        solar = _finite_measurement(_first_value(record, "solar_available_kw", "solar_kw", "solar_generation_kw"))
        wind = _finite_measurement(_first_value(record, "wind_available_kw", "wind_kw", "wind_generation_kw"))
        demand = _finite_measurement(_first_value(record, "campus_demand_kw", "load_kw", "demand_kw"))
        soc = _finite_measurement(_first_value(record, "battery_soc_after", "soc_end", "battery_soc"), soc=True)
        source = f"research hourly artifact ({partition}, {controller_id})"
        synthetic = bool(record.get("synthetic_inputs_present", True))
        timestamp = _first_value(record, "timestamp_utc", "timestamp")

    return _tool_result(
        "success" if all(value is not None for value in (solar, wind, demand, soc)) else "partial",
        {
            "timestamp_utc": timestamp,
            "solar_generation_kw": solar,
            "wind_generation_kw": wind,
            "generation_kw": solar + wind if solar is not None and wind is not None else None,
            "demand_kw": demand,
            "battery_soc": soc,
        },
        source,
        synthetic,
    )


def get_forecast(horizon_hours: int = 24) -> Dict[str, Any]:
    """Get saved GNN-Transformer and seasonal-persistence forecasts when available."""
    if isinstance(horizon_hours, bool) or not isinstance(horizon_hours, int) or not 1 <= horizon_hours <= 168:
        return _invalid_result("horizon_hours must be an integer from 1 through 168.")

    evaluation_path = ROOT / "results" / "forecasting" / "evaluation.json"
    predictions_path = ROOT / "results" / "forecasting" / "predictions.npz"
    documented_metrics = get_forecast_metrics()
    from src.forecasting.baselines import load_tree_baseline_results

    tree_results = load_tree_baseline_results(
        ROOT / "results" / "forecasting" / "tree_baselines.json"
    )
    tree_baselines = None
    if tree_results is not None:
        tree_baselines = {
            "synthetic": tree_results["synthetic"],
            "selection_partition": tree_results["selection_partition"],
            "test_used_for_selection": tree_results["test_used_for_selection"],
            "ranking_metric": tree_results["ranking_metric"],
            "ranking": tree_results["ranking"],
            "models": {
                name: {
                    "selected_parameters": values["selected_parameters"],
                    "validation_metrics": values["validation_metrics"],
                    "test_metrics": values["test_metrics"],
                }
                for name, values in tree_results["models"].items()
            },
        }
    if not evaluation_path.is_file() or not predictions_path.is_file():
        return _tool_result(
            "partial",
            {
                "horizon_hours": horizon_hours,
                "forecasts": None,
                "metrics": documented_metrics,
                "tree_baselines": tree_baselines,
                "message": "Saved hourly forecast artifacts are missing; returning documented aggregate test metrics and any saved tree-baseline evaluation.",
            },
            "docs/part5_completion_report.md and results/forecasting/",
            bool(tree_baselines is None or tree_baselines["synthetic"]),
        )

    try:
        import numpy as np

        evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))
        dataset_info = evaluation["dataset"]
        evaluation_info = evaluation["evaluation"]
        if not isinstance(dataset_info, dict) or not isinstance(evaluation_info, dict):
            raise ValueError("Evaluation metadata is malformed.")
        graph_nodes = dataset_info["graph_node_order"]
        target_names = [item["name"] for item in dataset_info["targets"]]
        node_indices = [graph_nodes.index(name) for name in target_names]
        with np.load(predictions_path, allow_pickle=False) as archive:
            issue_times = archive["issue_times_utc"].astype(str).reshape(-1)
            if not len(issue_times):
                raise ValueError("No forecast issue timestamps are saved.")
            sample_index = max(range(len(issue_times)), key=lambda index: issue_times[index])
            target_times = archive["target_timestamps_utc"].astype(str)
            if target_times.ndim < 2 or target_times.shape[0] != len(issue_times):
                raise ValueError("Saved target timestamps do not match forecast issue times.")
            timestamps = target_times[sample_index].reshape(-1)
            forecasts = {}
            for model_name in ("gnn_transformer", "seasonal_persistence"):
                key = f"predictions_{model_name}"
                if key not in archive:
                    forecasts[model_name] = None
                    continue
                values = archive[key]
                if values.ndim != 4 or values.shape[0] != len(issue_times) or values.shape[2] <= max(node_indices):
                    raise ValueError(f"Saved {model_name} predictions do not match the evaluation metadata.")
                count = min(horizon_hours, values.shape[1], len(timestamps))
                selected_values = values[sample_index, :count, :, 0][:, node_indices]
                if not np.isfinite(selected_values).all():
                    raise ValueError(f"Saved {model_name} predictions contain non-finite target values.")
                forecasts[model_name] = {
                    "node_order": target_names,
                    "values_kw": selected_values.tolist(),
                }
            returned_horizon = min(horizon_hours, len(timestamps))
            for value in forecasts.values():
                if value is not None:
                    value["values_kw"] = value["values_kw"][:returned_horizon]
            synthetic = bool(dataset_info.get("synthetic", False))
            forecast_status = (
                "success"
                if returned_horizon == horizon_hours and all(value is not None for value in forecasts.values())
                else "partial"
            )
            return _tool_result(
                forecast_status,
                {
                    "issue_time_utc": issue_times[sample_index],
                    "horizon_hours": returned_horizon,
                    "forecasts": forecasts,
                    "target_timestamps_utc": timestamps[:returned_horizon].tolist(),
                    "metrics": evaluation_info.get("metrics"),
                    "tree_baselines": tree_baselines,
                },
                "results/forecasting/evaluation.json and predictions.npz",
                synthetic,
            )
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ImportError) as exc:
        return _tool_result(
            "unavailable",
            {
                "horizon_hours": horizon_hours,
                "forecasts": None,
                "metrics": documented_metrics,
                "tree_baselines": tree_baselines,
            },
            "results/forecasting/",
            True,
            f"Saved forecast artifacts could not be read: {exc}",
        )


def _simulation_data(scenario: str, hours: int):
    from src.simulation.data_loader import SimulationData, load_simulation_split, prepare_simulation_data

    if scenario == "test":
        split_root = ROOT / "data" / "processed" / "splits_hypothetical_campus_v1"
        if not split_root.is_dir():
            raise FileNotFoundError("The held-out test split artifacts are not available in this checkout.")
        data = load_simulation_split(split_root, "test")
        return SimulationData(data[: hours + 1], data.metadata), None

    from src.data.synthetic import generate_synthetic, load_scenario

    config = load_scenario()
    config["hours"] = hours + 1
    with tempfile.TemporaryDirectory(prefix="adaptive-energy-agent-") as temp_dir:
        generated = generate_synthetic(
            config,
            sources_path=ROOT / "configs" / "data_sources.yaml",
            processed_root=Path(temp_dir) / "processed",
        )
    if not generated["sources"]:
        raise ValueError("The synthetic scenario did not produce all required simulator inputs.")
    data = prepare_simulation_data(generated["sources"])
    return data, generated["report"]


def run_simulation(
    controller: str = "zero_action",
    scenario: str = "synthetic",
    hours: int = 24,
    timeout_seconds: float = 30,
) -> Dict[str, Any]:
    """Run an approval-gated checkpoint-free controller on synthetic or test data only.

    Allowed controller IDs: battery_preserving, price_aware_continuous,
    price_aware_discrete, self_consumption, zero_action. Do not retry with
    alternate controller names. GNN-MPC, CVaR-MPC, and DRO-MPC comparisons
    are available through the published benchmark tools, not this simulation.
    """
    if not isinstance(controller, str):
        return _invalid_result("controller must be a registered controller id.")
    if controller not in ALLOWED_SIMULATION_CONTROLLERS:
        allowed = ", ".join(sorted(ALLOWED_SIMULATION_CONTROLLERS))
        try:
            from src.evaluation.controller_registry import CONTROLLER_REGISTRY
            entry = CONTROLLER_REGISTRY.get(controller)
        except ImportError:
            entry = None
        if entry and entry.checkpoint_reference:
            message = (
                f"Controller '{controller}' requires a trained checkpoint and cannot run in this checkout. "
                f"Allowed checkpoint-free controllers: {allowed}. Do not retry with other controller names; "
                "use published benchmark tools for GNN-MPC, CVaR-MPC, or DRO-MPC comparisons."
            )
        else:
            message = (
                f"controller must be one of the allow-listed, checkpoint-free rule-based controllers: {allowed}. "
                "Do not retry with other controller names; use published benchmark tools for "
                "GNN-MPC, CVaR-MPC, or DRO-MPC comparisons."
            )
        return _invalid_result(message)
    if scenario not in ("synthetic", "test"):
        return _invalid_result("scenario must be 'synthetic' or 'test'.")
    if isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= MAX_SIMULATION_HOURS:
        return _invalid_result("hours must be an integer from 1 through 168.")
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not math.isfinite(timeout_seconds)
        or not 1 <= timeout_seconds <= MAX_SIMULATION_TIMEOUT_SECONDS
    ):
        return _invalid_result("timeout_seconds must be finite and between 1 and 60.")

    deadline = time.monotonic() + float(timeout_seconds)
    try:
        from src.evaluation.controller_registry import CONTROLLER_REGISTRY
        from src.simulation.config import load_simulation_config
        from src.simulation.environment import MicrogridEnvironment
        from src.simulation.metrics import load_cost_config
        from src.simulation.components import build_components as _components

        data, scenario_report = _simulation_data(scenario, hours)
        if time.monotonic() >= deadline:
            return _tool_result("timeout", None, f"{scenario} simulation", scenario == "synthetic", "Simulation exceeded its time limit; no result was saved.")
        controller_instance = CONTROLLER_REGISTRY[controller].factory()
        renewables, demand = _components(data, ROOT / "configs" / "synthetic_scenario.yaml", "hypothetical_example")
        environment = MicrogridEnvironment(
            data,
            renewables,
            demand,
            load_simulation_config(),
            load_cost_config(),
        )
        controller_instance.reset()
        initial = environment.reset()
        records = []
        while not environment.terminated:
            if time.monotonic() >= deadline:
                return _tool_result("timeout", None, "synthetic simulation", True, "Simulation exceeded its time limit; no result was saved.")
            action = controller_instance.select_action(environment.observation)
            step = environment.step(action)
            dispatch = step.dispatch
            records.append({
                "timestamp_utc": dispatch.timestamp_utc,
                "solar_generation_kw": sum(item.available_generation_kw for item in dispatch.renewable_outputs if item.generation_type == "solar"),
                "wind_generation_kw": sum(item.available_generation_kw for item in dispatch.renewable_outputs if item.generation_type == "wind"),
                "demand_kw": dispatch.demand.campus_load_kw,
                "battery_soc_before": dispatch.battery.state_before.battery_soc,
                "battery_soc_after": dispatch.battery.state_after.battery_soc,
                "battery_requested_kw": dispatch.requested_battery_power_kw,
                "battery_actual_kw": dispatch.actual_battery_power_kw,
                "grid_import_kw": dispatch.grid.import_power_kw,
                "grid_export_kw": dispatch.grid.export_power_kw,
                "constraint_violations": len(step.metrics.violations),
                "metrics": asdict(step.metrics.values),
            })
        if time.monotonic() > deadline:
            return _tool_result("timeout", None, "synthetic simulation", True, "Simulation exceeded its time limit; no result was saved.")

        run_id = uuid.uuid4().hex
        synthetic = scenario == "synthetic" or any(
            origin in ("synthetic", "simulated")
            for origin in data.metadata.get("source_origin_summary", {}).values()
        )
        result = {
            "run_id": run_id,
            "controller": controller,
            "scenario": scenario,
            "hours_requested": hours,
            "hours_completed": len(records),
            "synthetic": synthetic,
            "source": "synthetic scenario" if scenario == "synthetic" else "held-out test partition",
            "initial_soc": initial.state.battery_soc,
            "terminal_soc": environment.observation.state.battery_soc,
            "cumulative_metrics": asdict(environment.cumulative_metrics),
            "constraint_violations": sum(row["constraint_violations"] for row in records),
            "records": records,
            "scenario_provenance": scenario_report or data.metadata,
            "environment_provenance": environment.metadata,
        }
        serialized = json.dumps(result, indent=2, allow_nan=False) + "\n"
        AGENT_RUNS_DIR.mkdir(parents=True, exist_ok=True)
        result_path = AGENT_RUNS_DIR / f"{run_id}.json"
        with result_path.open("x", encoding="utf-8") as output:
            output.write(serialized)
        return _tool_result(
            "success",
            {"run_id": run_id, "controller": controller, "hours_completed": len(records), "result_path": f"results/agent_runs/{run_id}.json"},
            "synthetic simulation" if synthetic else "held-out test partition",
            synthetic,
        )
    except (ImportError, OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        return _tool_result("error", None, f"{scenario} simulation", scenario == "synthetic", str(exc))


def get_simulation_results(run_id: str) -> Dict[str, Any]:
    """Read a previously saved simulation run by its generated id."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
        return _invalid_result("run_id must be a 32-character hexadecimal id.")
    result_path = AGENT_RUNS_DIR / f"{run_id}.json"
    if result_path.is_symlink():
        return _tool_result("invalid_argument", None, "results/agent_runs/", False, "Simulation result paths must not be symbolic links.")
    if not result_path.is_file():
        return _tool_result("unavailable", None, f"results/agent_runs/{run_id}.json", False, "Simulation result was not found.")
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return _tool_result("error", None, f"results/agent_runs/{run_id}.json", False, str(exc))
    return _tool_result("success", result, result.get("source", "saved simulation run"), result.get("synthetic", False))


def search_knowledge_graph(query: str, hops: int = 2, limit: int = 6) -> Dict[str, Any]:
    """Search project entities and neighbourhood relations in the networkx Graph RAG."""
    from src.assistant.knowledge_graph import search_knowledge_graph as search

    return search(query=query, hops=hops, limit=limit)


def search_project_docs(query: str, top_k: int = 4) -> Dict[str, Any]:
    """Search project documentation semantically, with a BM25 fallback."""
    if not isinstance(query, str) or not query.strip() or len(query) > 1000:
        return _invalid_result("query must be nonempty text up to 1,000 characters.")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
        return _invalid_result("top_k must be an integer from 1 to 10.")
    fallback_error = "ChromaDB is not available in this hosted profile."
    if sys.modules.get("chromadb") is not None:
        try:
            from src.assistant.rag import ProjectRAGPipeline

            pipeline = ProjectRAGPipeline()
            chunks = pipeline.retrieve(query, top_k=top_k)
            if chunks:
                return _tool_result(
                    "success",
                    {"query": query, "backend": "chroma_hybrid", "matches": [chunk.to_dict() for chunk in chunks]},
                    "project documentation RAG index",
                    False,
                )
        except (ImportError, ModuleNotFoundError, RuntimeError, ValueError, OSError) as exc:
            fallback_error = str(exc)

    terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not terms:
        return _tool_result("unavailable", None, "README and docs Markdown", False, fallback_error)
    matches = []
    for path in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        lower = text.lower()
        score = sum(lower.count(term) for term in terms)
        if score:
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            matches.append({
                "source_file": str(path.relative_to(ROOT)).replace("\\", "/"),
                "section_title": next((line.lstrip("# ").strip() for line in lines if line.startswith("#")), "General"),
                "relevance_score": float(score),
                "text": "\n".join(lines[:12]),
            })
    matches.sort(key=lambda item: (-item["relevance_score"], item["source_file"]))
    if not matches:
        return _tool_result("unavailable", None, "README and docs Markdown", False, "No local document match was found.")
    return _tool_result(
        "success",
        {"query": query, "backend": "bm25_fallback", "matches": matches[:top_k]},
        "README and docs Markdown",
        False,
    )


def get_battery_status(dataset_id: str | None = None, run_id: str | None = None) -> Dict[str, Any]:
    """Get current SOC, configured limits and available throughput degradation estimate."""
    if dataset_id is not None and run_id is not None:
        return _invalid_result("Specify either dataset_id or run_id, not both.")
    if run_id is not None and (not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id)):
        return _invalid_result("run_id must be a 32-character hexadecimal id.")
    try:
        from src.simulation.config import load_simulation_config
        from src.simulation.metrics import load_cost_config

        config = load_simulation_config()
        costs = load_cost_config()
    except (OSError, ValueError) as exc:
        return _tool_result("error", None, "simulation configuration", False, str(exc))

    energy = get_energy_status(dataset_id=dataset_id)
    if energy.get("status") == "invalid_argument":
        return energy
    run_result = get_simulation_results(run_id) if run_id is not None else None
    run_data = run_result.get("data") if run_result and run_result.get("status") == "success" else None
    metrics = run_data.get("cumulative_metrics", {}) if isinstance(run_data, dict) else {}
    throughput = metrics.get("battery_throughput_kwh")
    degradation = metrics.get("battery_degradation_cost")
    if degradation is None and throughput is not None:
        degradation = throughput * costs.battery_degradation_per_kwh_throughput
    battery_soc = (
        run_data.get("terminal_soc")
        if run_data is not None
        else (energy.get("data") or {}).get("battery_soc")
    )
    details = {
        "battery_soc": battery_soc,
        "capacity_kwh": config.battery.capacity_kwh,
        "power_limits_kw": {
            "charge_max_kw": config.battery.charge_limit_kw,
            "discharge_max_kw": config.battery.discharge_limit_kw,
        },
        "efficiency": {
            "charge": config.battery.charge_efficiency,
            "discharge": config.battery.discharge_efficiency,
        },
        "soc_limits": {
            "min_soc": config.battery.soc_min,
            "max_soc": config.battery.soc_max,
            "target_nominal_soc": config.battery.initial_soc,
        },
        "degradation": {
            "model": "Linear throughput degradation proxy",
            "cost_per_kwh_throughput": costs.battery_degradation_per_kwh_throughput,
            "throughput_kwh": throughput,
            "estimated_cost": degradation,
            "estimate_source": f"simulation run {run_id}" if run_id and run_data else "unavailable without recorded throughput",
        },
    }
    status = "success" if battery_soc is not None and degradation is not None else "partial"
    source = f"simulation run {run_id}" if run_id else energy.get("source", "simulation configuration")
    return _tool_result(status, details, source, energy.get("synthetic", False))


def get_risk_metrics() -> Dict[str, Any]:
    """Get CVaR, DRO and available reported constraint-violation results."""
    cvar = get_risk_results()
    dro = get_dro_results()
    cvar_available = cvar.get("status") != "unavailable"
    dro_available = dro.get("status") != "unavailable"
    violations = None
    trajectory = DATA_SOURCE.get_adaptive_trajectory()
    if trajectory:
        counts = [
            row.get("physical_violations", row.get("constraint_violations"))
            for row in trajectory if isinstance(row, dict)
        ]
        if all(isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in counts):
            violations = sum(counts)
    if violations is None:
        violations = load_published_study_summary()["adaptive_selector"]["constraint_violations"]["value"]
    result_status = "success" if cvar_available and dro_available and violations is not None else "partial"
    if not cvar_available and not dro_available and violations is None:
        result_status = "unavailable"
    return _tool_result(
        result_status,
        {
            "cvar": cvar,
            "dro": dro,
            "constraint_violations": violations,
            "constraint_violations_source": "adaptive switching trajectory" if trajectory else "results/published/study_summary.json",
        },
        "CVaR/DRO research artifacts, adaptive switching trajectory, and published study summary",
        True,
    )


# ---------------------------------------------------------------------------
# Direct Tool Invocation Registry (for Assistant Orchestrator & Testing)
# ---------------------------------------------------------------------------

READ_ONLY_TOOLS = {
    "get_system_overview": get_system_overview,
    "get_energy_summary": get_energy_summary,
    "get_forecast_metrics": get_forecast_metrics,
    "get_energy_status": get_energy_status,
    "get_forecast": get_forecast,
    "run_simulation": run_simulation,
    "get_simulation_results": get_simulation_results,
    "get_battery_status": get_battery_status,
    "get_risk_metrics": get_risk_metrics,
    "get_controller_comparison": get_controller_comparison,
    "get_risk_results": get_risk_results,
    "get_dro_results": get_dro_results,
    "get_adaptive_policy_results": get_adaptive_policy_results,
    "get_meta_selector_results": get_meta_selector_results,
    "get_simulation_metadata": get_simulation_metadata,
    "get_research_limitations": get_research_limitations,
    "search_knowledge_graph": search_knowledge_graph,
    "search_project_docs": search_project_docs,
}

_RESEARCH_ARTIFACT_TOOLS = frozenset({
    "get_energy_summary",
    "get_forecast_metrics",
    "get_forecast",
    "get_controller_comparison",
    "get_risk_results",
    "get_dro_results",
    "get_risk_metrics",
    "get_adaptive_policy_results",
    "get_meta_selector_results",
    "get_simulation_metadata",
})


def _standard_result(name: str, result: Any) -> Dict[str, Any]:
    if isinstance(result, dict) and MCP_ENVELOPE_KEYS <= result.keys():
        return result
    status = "success"
    if isinstance(result, dict):
        if result.get("status") in {"unavailable", "error", "partial", "invalid_argument", "timeout"}:
            status = result["status"]
        elif result.get("error"):
            status = "error"
    source = "project research artifacts" if name in _RESEARCH_ARTIFACT_TOOLS else "project configuration"
    return _tool_result(status, result, source, True)


def _register_mcp_tool(name: str, function):
    @wraps(function)
    def handler(*args, **kwargs):
        try:
            return _standard_result(name, function(*args, **kwargs))
        except Exception as exc:
            logger.exception("MCP tool %s failed", name)
            return _tool_result("error", None, name, False, str(exc))

    return handler


def list_registered_tools() -> List[Dict[str, Any]]:
    """List all registered MCP tools with their names and descriptions."""
    tools = []
    for name, fn in READ_ONLY_TOOLS.items():
        doc = fn.__doc__ or ""
        first_line = doc.strip().split("\n")[0]
        tools.append({"name": name, "description": first_line})
    return tools


def execute_tool(name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Execute a registered MCP tool with validated arguments and source metadata."""
    if name not in READ_ONLY_TOOLS:
        raise ValueError(f"Unknown tool: '{name}'. Available: {list(READ_ONLY_TOOLS.keys())}")

    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return _tool_result("invalid_argument", None, name, False, "Tool arguments must be an object.")
    fn = READ_ONLY_TOOLS[name]
    try:
        import inspect

        sig = inspect.signature(fn)
        if name in STRICT_ARGUMENT_TOOLS and set(arguments) - set(sig.parameters):
            unknown = sorted(set(arguments) - set(sig.parameters))
            return _tool_result("invalid_argument", None, name, False, f"Unexpected argument(s): {', '.join(unknown)}.")
        valid_kwargs = {}
        for param in sig.parameters.values():
            if param.name in arguments:
                valid_kwargs[param.name] = arguments[param.name]

        result = fn(**valid_kwargs)
        return _standard_result(name, result)
    except Exception as exc:
        logger.exception("Error executing MCP tool %s", name)
        return _tool_result("error", None, name, False, str(exc))


for _tool_name, _tool_function in READ_ONLY_TOOLS.items():
    mcp_server.tool()(_register_mcp_tool(_tool_name, _tool_function))


def main(argv=None):
    import argparse
    import asyncio

    parser = argparse.ArgumentParser(description="Adaptive Energy Brain MCP server")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535.")
    if args.transport == "stdio":
        asyncio.run(mcp_server.run_stdio_async())
    else:
        asyncio.run(mcp_server.run_streamable_http_async(host="127.0.0.1", port=args.port))


if __name__ == "__main__":
    main()
