"""Local synthetic-data pipeline: validate, forecast, simulate, and persist.

One-shot run:
    python -m flows.energy_pipeline --hours 24

Daily 07:00 local-time schedule example:
    python -m flows.energy_pipeline --serve-daily
"""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from typing import Any

from prefect import flow, task
from prefect.schedules import Cron

from src.assistant.mcp_server import get_simulation_results, run_simulation
from src.data.synthetic import generate_synthetic, load_scenario
from src.simulation.data_loader import prepare_simulation_data
from src.storage.warehouse import (
    DEFAULT_WAREHOUSE_ROOT,
    cost_summary,
    renewable_utilisation_summary,
    write_simulation_results,
    write_time_series,
)


ROOT = Path(__file__).resolve().parents[1]


@task(name="validate-synthetic-inputs")
def validate_synthetic_inputs() -> dict[str, Any]:
    """Generate an isolated synthetic sample and validate it with Part 2/3 loaders."""
    scenario = deepcopy(load_scenario())
    scenario["hours"] = 49
    with tempfile.TemporaryDirectory(prefix="adaptive-energy-prefect-") as temp_dir:
        generated = generate_synthetic(
            scenario,
            sources_path=ROOT / "configs" / "data_sources.yaml",
            processed_root=Path(temp_dir) / "processed",
        )
    if not generated["sources"]:
        raise ValueError(
            "Synthetic inputs could not be generated; the configured sources "
            "are protected or unavailable."
        )
    data = prepare_simulation_data(generated["sources"])
    if len(data) < 48:
        raise ValueError("Validated synthetic data must contain at least 48 hourly rows.")
    rows = list(data)
    demand = [row.campus_load_kw for row in rows]
    return {
        "history_demand_kw": demand[:24],
        "target_timestamps_utc": [row.timestamp_utc for row in rows[24:48]],
        "issue_time_utc": rows[23].timestamp_utc,
        "source": "src.data.synthetic with Part 2/3 validation",
        "synthetic": True,
        "seed": scenario["seed"],
        "scenario_id": scenario["scenario_id"],
    }


@task(name="forecast-baselines")
def forecast_baselines(validated: dict[str, Any]) -> list[dict[str, Any]]:
    """Create a causal 24-hour seasonal-persistence forecast for generated input."""
    from src.forecasting.baselines import seasonal_persistence_forecast

    history = validated["history_demand_kw"]
    predictions = seasonal_persistence_forecast(history, 24).tolist()
    return [
        {
            "timestamp_utc": timestamp,
            "forecast_issue_time_utc": validated["issue_time_utc"],
            "forecast_model": "seasonal_persistence",
            "forecast_demand_kw": float(value),
            "source": validated["source"],
            "synthetic": True,
            "seed": validated["seed"],
        }
        for timestamp, value in zip(validated["target_timestamps_utc"], predictions)
    ]


@task(name="persist-forecast-baseline")
def persist_forecast_baseline(
    records: list[dict[str, Any]], warehouse_root: str | Path
) -> list[dict]:
    return write_time_series(records, root=warehouse_root)


@task(name="run-synthetic-simulation")
def run_synthetic_simulation(hours: int) -> dict[str, Any]:
    result = run_simulation(
        controller="zero_action",
        scenario="synthetic",
        hours=hours,
        timeout_seconds=60,
    )
    if result.get("status") != "success":
        raise RuntimeError(f"Synthetic simulation did not complete: {result}")
    return result["data"]


@task(name="persist-simulation-results")
def persist_simulation_results(
    simulation: dict[str, Any], warehouse_root: str | Path
) -> dict[str, Any]:
    run_id = simulation["run_id"]
    result = get_simulation_results(run_id)
    if result.get("status") != "success" or not isinstance(result.get("data"), dict):
        raise RuntimeError(f"Saved simulation result could not be retrieved: {result}")
    data = result["data"]
    rows = data.get("records")
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("Completed simulation has no result records to persist.")
    provenance = data.get("scenario_provenance", {})
    scenario = provenance.get("scenario", {}) if isinstance(provenance, dict) else {}
    currency_code = scenario.get("currency_code") if isinstance(scenario, dict) else None
    persisted_rows = [
        {**row, **({"currency_code": currency_code} if currency_code else {})}
        for row in rows
    ]
    paths = write_simulation_results(run_id, persisted_rows, root=warehouse_root)
    return {
        "run_id": run_id,
        "paths": paths,
        "cost_summary": cost_summary(root=warehouse_root),
        "renewable_utilisation": renewable_utilisation_summary(root=warehouse_root),
    }


@flow(name="adaptive-energy-local-pipeline", log_prints=False)
def energy_pipeline(
    hours: int = 24,
    warehouse_root: str | Path = DEFAULT_WAREHOUSE_ROOT,
) -> dict[str, Any]:
    """Validate synthetic input, persist a baseline, simulate, and save results."""
    if isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= 168:
        raise ValueError("hours must be an integer from 1 through 168.")
    validated = validate_synthetic_inputs()
    forecasts = forecast_baselines(validated)
    forecast_paths = persist_forecast_baseline(forecasts, warehouse_root)
    simulation = run_synthetic_simulation(hours)
    persisted = persist_simulation_results(simulation, warehouse_root)
    return {
        "status": "complete",
        "source": validated["source"],
        "synthetic": True,
        "forecast_issue_time_utc": validated["issue_time_utc"],
        "forecast_rows": len(forecasts),
        "forecast_paths": forecast_paths,
        "simulation": simulation,
        "persisted_simulation": persisted,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours", type=int, default=24, help="Synthetic simulation hours (1-168).")
    parser.add_argument("--serve-daily", action="store_true", help="Serve a daily 07:00 local-time deployment.")
    parser.add_argument("--warehouse-root", type=Path, default=DEFAULT_WAREHOUSE_ROOT)
    args = parser.parse_args(argv)
    if args.serve_daily:
        energy_pipeline.serve(
            name="adaptive-energy-daily-0700",
            schedule=Cron("0 7 * * *", timezone="Asia/Dhaka"),
            parameters={"hours": args.hours, "warehouse_root": str(args.warehouse_root)},
        )
        return 0
    result = energy_pipeline(hours=args.hours, warehouse_root=args.warehouse_root)
    print(json.dumps(result, indent=2, allow_nan=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
