"""Run a small CPU PatchTST baseline on the project synthetic scenario."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.synthetic import generate_synthetic, load_scenario
from src.forecasting.hf_baseline import evaluate_patchtst


def main() -> None:
    config = load_scenario()
    config["hours"] = 2160
    config["generate_categories"] = ["demand"]
    config["allow_latent_weather"] = True
    generated = generate_synthetic(config)
    demand = next(source["data"] for source in generated["sources"] if source["category"] == "demand")
    series = (
        demand.groupby("timestamp_utc", sort=True)["building_load_kw"]
        .sum()
        .to_numpy(dtype="float32")
    )
    result = evaluate_patchtst(series, epochs=3, seed=config["seed"])
    print(json.dumps({
        "dataset": "project_synthetic_scenario",
        "label": "SYNTHETIC_SCENARIO_NOT_MEASURED",
        "split": "chronological 70/15/15; train-only standardization; no cross-boundary windows",
        "model": "randomly initialized Hugging Face PatchTST, CPU",
        "result": result.__dict__,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
