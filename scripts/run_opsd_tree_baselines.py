"""Fit/select/evaluate the shared RandomForest and XGBoost baselines on OPSD.

Run with the verified local cache:
    python -m scripts.run_opsd_tree_baselines --start 2020-09-01 --end 2020-10-01

The optional synthetic fixture is for smoke testing only and is labeled as such.
"""

import argparse
import json
from pathlib import Path

from src.data.opsd import load_opsd
from src.forecasting.baselines import run_tree_baselines, save_tree_baseline_results
from src.forecasting.opsd import build_opsd_tree_loaders


def run_experiment(*, start=None, end=None, use_synthetic_fixture=False, output=None):
    dataset = load_opsd(
        start=start,
        end=end,
        allow_synthetic_fixture=use_synthetic_fixture,
    )
    loaders, provenance = build_opsd_tree_loaders(dataset)
    results = run_tree_baselines(loaders, data_provenance=provenance)
    artifact = (
        save_tree_baseline_results(results, Path(output))
        if output is not None
        else None
    )
    return {"results": results, "artifact": artifact}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", help="UTC inclusive start (hourly boundary)")
    parser.add_argument("--end", help="UTC exclusive end (hourly boundary)")
    parser.add_argument(
        "--use-synthetic-fixture",
        action="store_true",
        help="Use only the explicitly synthetic OPSD-format test fixture.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional new JSON artifact path; existing files are never overwritten.",
    )
    args = parser.parse_args(argv)
    outcome = run_experiment(
        start=args.start,
        end=args.end,
        use_synthetic_fixture=args.use_synthetic_fixture,
        output=args.output,
    )
    result = outcome["results"]
    print(
        json.dumps(
            {
                "source": result["source"],
                "synthetic": result["synthetic"],
                "country_scope": result["data_provenance"]["country_scope"],
                "ranking": result["ranking"],
                "selection_partition": result["selection_partition"],
                "test_used_for_selection": result["test_used_for_selection"],
                "artifact": outcome["artifact"],
            },
            indent=2,
            allow_nan=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
