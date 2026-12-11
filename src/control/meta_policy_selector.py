"""Causal k-nearest-neighbour policy selection from synthetic episode outcomes."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import platform
from pathlib import Path
import tempfile
from typing import Sequence

import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.control.adaptive_policy_selector import AdaptivePolicySelector
from src.control.scenario_generator import CausalScenarioGenerator
from src.data.synthetic import generate_synthetic, load_scenario
from src.evaluation.controller_registry import CONTROLLER_REGISTRY
from src.simulation.components import build_components
from src.simulation.data_loader import SimulationData, prepare_simulation_data
from src.simulation.environment import MicrogridEnvironment
from src.simulation.metrics import load_cost_config
from src.simulation.config import load_simulation_config

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results" / "meta_selector"
SUMMARY_PATH = RESULTS_DIR / "summary.json"
TRAINING_DATA_PATH = RESULTS_DIR / "training_data.json"
CHECKPOINT_FREE_CONTROLLERS = (
    "zero_action",
    "price_aware_continuous",
    "price_aware_discrete",
    "self_consumption",
    "battery_preserving",
)
FEATURE_NAMES = (
    "hour",
    "soc",
    "import_price_usd",
    "export_price_usd",
    "demand_kw",
    "solar_kw",
    "wind_kw",
    "renewables_kw",
    "net_deficit_kw",
    "is_peak_tariff",
    "is_extreme_price",
    "is_solar_window",
    "has_abundant_solar",
)
ADAPTIVE_PROXY_CONTROLLERS = {
    "mpc_gnn_transformer": "self_consumption",
    "mpc_seasonal_persistence": "zero_action",
    "mpc_cvar_balanced": "price_aware_continuous",
    "mpc_dro_robust": "battery_preserving",
}


def _features_from_observation(observation, extractor: AdaptivePolicySelector) -> list[float]:
    values = extractor.extract_observable_features(observation)
    return [float(values[name]) for name in FEATURE_NAMES]


class MetaPolicySelector:
    """Choose one allow-listed controller from the current causal observation."""

    def __init__(
        self,
        training_features: Sequence[Sequence[float]] | None = None,
        labels: Sequence[str] | None = None,
        *,
        n_neighbors: int = 5,
    ) -> None:
        if isinstance(n_neighbors, bool) or not isinstance(n_neighbors, int) or n_neighbors < 1:
            raise ValueError("n_neighbors must be a positive integer.")
        self.n_neighbors = n_neighbors
        self._classifier = None
        self._feature_extractor = AdaptivePolicySelector()
        if training_features is not None or labels is not None:
            if training_features is None or labels is None:
                raise ValueError("training_features and labels must be supplied together.")
            self.fit(training_features, labels)

    def fit(self, training_features: Sequence[Sequence[float]], labels: Sequence[str]) -> None:
        features = np.asarray(training_features, dtype=np.float64)
        if features.ndim != 2 or features.shape[1] != len(FEATURE_NAMES) or not np.isfinite(features).all():
            raise ValueError(f"Training features must be finite rows with {len(FEATURE_NAMES)} columns.")
        targets = list(labels)
        if features.shape[0] != len(targets) or not targets:
            raise ValueError("Training features and labels must have the same nonzero row count.")
        if any(label not in CHECKPOINT_FREE_CONTROLLERS for label in targets):
            raise ValueError("Training labels must name allow-listed checkpoint-free controllers.")
        classifier = make_pipeline(
            StandardScaler(),
            KNeighborsClassifier(
                n_neighbors=min(self.n_neighbors, len(targets)),
                weights="distance",
            ),
        )
        classifier.fit(features, targets)
        self._classifier = classifier

    def select_controller(self, observation) -> str:
        if self._classifier is None:
            raise ValueError("Fit the meta-policy selector before selecting a controller.")
        features = _features_from_observation(observation, self._feature_extractor)
        return str(self._classifier.predict(np.asarray([features], dtype=np.float64))[0])

    def select_from_features(self, features: Sequence[float]) -> str:
        if self._classifier is None:
            raise ValueError("Fit the meta-policy selector before selecting a controller.")
        row = np.asarray(features, dtype=np.float64)
        if row.shape != (len(FEATURE_NAMES),) or not np.isfinite(row).all():
            raise ValueError(f"features must be a finite vector with {len(FEATURE_NAMES)} entries.")
        return str(self._classifier.predict(row.reshape(1, -1))[0])

    @classmethod
    def from_training_data(cls, path: str | Path = TRAINING_DATA_PATH) -> MetaPolicySelector:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Training data must be a JSON object.")
        if payload.get("feature_names") != list(FEATURE_NAMES):
            raise ValueError("Training data feature contract does not match this selector.")
        rows = payload.get("training_rows")
        if not isinstance(rows, list) or not rows:
            raise ValueError("Training data must contain at least one labeled row.")
        return cls(
            [row["features"] for row in rows],
            [row["label"] for row in rows],
            n_neighbors=payload.get("n_neighbors", 5),
        )


def load_meta_selector_summary(path: str | Path = SUMMARY_PATH) -> dict:
    """Load the committed, held-out experiment summary."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Meta-selector summary has an unsupported schema.")
    if not isinstance(payload.get("evaluation"), dict) or not isinstance(payload["evaluation"].get("strategies"), dict):
        raise ValueError("Meta-selector summary is missing its evaluation strategy metrics.")
    return payload


def _synthetic_episode(episode_id: int, seed: int, horizon_hours: int, extractor: AdaptivePolicySelector):
    rng = np.random.default_rng(seed)
    start_hour = int(rng.integers(0, 24))
    start = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=episode_id % 28, hours=start_hour)
    config = load_scenario()
    config["hours"] = horizon_hours + 1
    config["seed"] = seed
    config["start_utc"] = start.isoformat().replace("+00:00", "Z")

    with tempfile.TemporaryDirectory(prefix="meta-policy-episode-") as temp_dir:
        generated = generate_synthetic(
            config,
            sources_path=ROOT / "configs" / "data_sources.yaml",
            processed_root=Path(temp_dir) / "processed",
        )
    nominal_data = prepare_simulation_data(generated["sources"])
    nominal = list(nominal_data)
    generator = CausalScenarioGenerator(seed=seed)
    scenarios = generator.generate_scenarios(
        [row.campus_load_kw for row in nominal],
        [row.pv_available_kw for row in nominal],
        [row.wind_available_kw for row in nominal],
        [row.import_price for row in nominal],
        [row.export_price for row in nominal],
        num_scenarios=5,
    )
    scenario = scenarios[episode_id % len(scenarios)]
    transformed = []
    for index, row in enumerate(nominal):
        baseline_load = row.campus_load_kw
        factor = scenario.demand_kw[index] / baseline_load if baseline_load else 1.0
        transformed.append(type(row)(
            timestamp_utc=row.timestamp_utc,
            pv_available_kw=scenario.solar_generation_kw[index],
            wind_available_kw=scenario.wind_generation_kw[index],
            campus_load_kw=scenario.demand_kw[index],
            import_price=scenario.import_price[index],
            export_price=scenario.export_price[index],
            building_loads_kw={key: value * factor for key, value in row.building_loads_kw.items()},
            pv_asset_powers_kw={key: scenario.solar_generation_kw[index] for key in row.pv_asset_powers_kw},
            wind_asset_powers_kw={key: scenario.wind_generation_kw[index] for key in row.wind_asset_powers_kw},
        ))
    metadata = nominal_data.metadata
    metadata["meta_selector_episode"] = {
        "episode_id": episode_id,
        "seed": seed,
        "scenario_id": scenario.scenario_id,
        "scenario_name": scenario.name,
        "source": "CausalScenarioGenerator over generated synthetic nominal profiles",
        "synthetic": True,
    }
    data = SimulationData(transformed, metadata)
    environment = MicrogridEnvironment(
        data,
        *build_components(data, ROOT / "configs" / "synthetic_scenario.yaml", "hypothetical_example"),
        load_simulation_config(),
        load_cost_config(),
    )
    initial_observation = environment.reset()
    features = _features_from_observation(initial_observation, extractor)
    return data, features, scenario.name


def _run_controller(data: SimulationData, controller) -> dict:
    controller.reset()
    renewables, demand = build_components(
        data,
        ROOT / "configs" / "synthetic_scenario.yaml",
        "hypothetical_example",
    )
    environment = MicrogridEnvironment(data, renewables, demand, load_simulation_config(), load_cost_config())
    environment.reset()
    while not environment.terminated:
        environment.step(controller.select_action(environment.observation))
    return {
        "cost_usd": float(environment.cumulative_metrics.net_operating_cost),
        "violations": sum(len(step.violations) for step in environment.step_metrics),
    }


def _new_rule_based_selector():
    candidates = {
        selector_id: CONTROLLER_REGISTRY[controller_id].factory()
        for selector_id, controller_id in ADAPTIVE_PROXY_CONTROLLERS.items()
    }
    return AdaptivePolicySelector(candidate_controllers=candidates)


def _mean(values: Sequence[float]) -> float | None:
    return round(float(np.mean(values)), 6) if values else None


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_meta_selector_experiment(
    *,
    episodes: int = 200,
    seed: int = 42012,
    horizon_hours: int = 12,
    output_dir: str | Path = RESULTS_DIR,
) -> dict:
    """Generate, train and evaluate a held-out synthetic meta-policy experiment."""
    if isinstance(episodes, bool) or not isinstance(episodes, int) or episodes < 200:
        raise ValueError("episodes must be an integer of at least 200.")
    if isinstance(horizon_hours, bool) or not isinstance(horizon_hours, int) or horizon_hours < 2:
        raise ValueError("horizon_hours must be an integer of at least 2.")
    train_count = int(episodes * 0.8)
    if train_count < 1 or train_count >= episodes:
        raise ValueError("The requested episode count does not leave training and held-out episodes.")

    extractor = AdaptivePolicySelector()
    episode_rows = []
    scenario_counts: dict[str, int] = {}
    for episode_id in range(episodes):
        episode_seed = seed + episode_id
        data, features, scenario_name = _synthetic_episode(
            episode_id,
            episode_seed,
            horizon_hours,
            extractor,
        )
        scenario_counts[scenario_name] = scenario_counts.get(scenario_name, 0) + 1
        outcomes = {
            controller_id: _run_controller(data, CONTROLLER_REGISTRY[controller_id].factory())
            for controller_id in CHECKPOINT_FREE_CONTROLLERS
        }
        feasible = [
            controller_id for controller_id, outcome in outcomes.items()
            if outcome["violations"] == 0
        ]
        label = min(feasible, key=lambda controller_id: outcomes[controller_id]["cost_usd"]) if feasible else None
        episode_rows.append({
            "episode_id": episode_id,
            "data": data,
            "features": features,
            "scenario_name": scenario_name,
            "outcomes": outcomes,
            "label": label,
        })

    training = [row for row in episode_rows[:train_count] if row["label"] is not None]
    if not training:
        raise RuntimeError("No training episode had a zero-violation controller.")
    training_data = {
        "schema_version": 1,
        "feature_names": list(FEATURE_NAMES),
        "n_neighbors": 5,
        "training_rows": [
            {
                "episode_id": row["episode_id"],
                "seed": seed + row["episode_id"],
                "scenario_name": row["scenario_name"],
                "features": row["features"],
                "label": row["label"],
                "controller_outcomes": row["outcomes"],
            }
            for row in training
        ],
    }
    selector = MetaPolicySelector(
        [row["features"] for row in training],
        [row["label"] for row in training],
    )

    heldout = [row for row in episode_rows[train_count:] if row["label"] is not None]
    if not heldout:
        raise RuntimeError("No held-out episode had a zero-violation oracle controller.")
    evaluation: dict[str, list[dict]] = {
        "meta_knn": [],
        "rule_based_adaptive": [],
        **{controller_id: [] for controller_id in CHECKPOINT_FREE_CONTROLLERS},
    }
    oracle_costs = []
    for row in heldout:
        oracle_cost = min(
            outcome["cost_usd"]
            for outcome in row["outcomes"].values()
            if outcome["violations"] == 0
        )
        oracle_costs.append(oracle_cost)
        selected = selector.select_from_features(row["features"])
        evaluation["meta_knn"].append(row["outcomes"][selected])
        evaluation["rule_based_adaptive"].append(
            _run_controller(row["data"], _new_rule_based_selector())
        )
        for controller_id in CHECKPOINT_FREE_CONTROLLERS:
            evaluation[controller_id].append(row["outcomes"][controller_id])

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    training_path = output / "training_data.json"
    heldout_path = output / "heldout_data.json"
    summary_path = output / "summary.json"
    provenance_path = output / "summary.provenance.json"
    if any(path.exists() for path in (training_path, heldout_path, summary_path, provenance_path)):
        raise FileExistsError(f"Refusing to overwrite existing meta-selector artifacts in {output}.")
    training_path.write_text(json.dumps(training_data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    heldout_data = {
        "schema_version": 1,
        "feature_names": list(FEATURE_NAMES),
        "heldout_rows": [
            {
                "episode_id": row["episode_id"],
                "seed": seed + row["episode_id"],
                "scenario_name": row["scenario_name"],
                "features": row["features"],
                "oracle_best_controller": row["label"],
                "controller_outcomes": row["outcomes"],
            }
            for row in heldout
        ],
    }
    heldout_path.write_text(json.dumps(heldout_data, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    comparisons = {}
    for strategy, results in evaluation.items():
        costs = [result["cost_usd"] for result in results]
        violations = sum(result["violations"] for result in results)
        comparisons[strategy] = {
            "episodes": len(results),
            "mean_cost_usd": _mean(costs),
            "total_constraint_violations": violations,
            "mean_regret_vs_oracle_best_single_controller_usd": _mean(
                [cost - oracle for cost, oracle in zip(costs, oracle_costs)]
            ),
        }
    result = {
        "schema_version": 1,
        "experiment": {
            "seed": seed,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "synthetic_episodes": episodes,
            "training_episodes": train_count,
            "heldout_episodes": len(heldout),
            "episode_dispatch_hours": horizon_hours,
            "scenario_counts": scenario_counts,
            "scenario_generator": "CausalScenarioGenerator",
            "synthetic_scenario_source": "configs/synthetic_scenario.yaml",
            "origin": "synthetic",
            "heldout_is_separate_from_training": True,
        },
        "features": {
            "names": list(FEATURE_NAMES),
            "available_at_decision_time": True,
            "source": "initial causal AgentObservation; no future realized rows or simulator metrics",
        },
        "label": "Lowest episode net operating cost among allow-listed controllers with zero constraint violations.",
        "model": {
            "algorithm": "scikit-learn StandardScaler + KNeighborsClassifier",
            "n_neighbors": 5,
            "weights": "distance",
            "scaling": "StandardScaler fitted on training episodes only",
            "training_rows": len(training),
            "training_data_file": training_path.name,
            "heldout_data_file": heldout_path.name,
        },
        "evaluation": {
            "partition": "held-out synthetic episodes only",
            "oracle_best_single_controller_mean_cost_usd": _mean(oracle_costs),
            "strategies": comparisons,
        },
        "adaptive_selector_proxy_mapping": deepcopy(ADAPTIVE_PROXY_CONTROLLERS),
        "reproducibility": {
            "source_configuration_sha256": _sha256_file(ROOT / "configs" / "synthetic_scenario.yaml"),
            "source_catalog_sha256": _sha256_file(ROOT / "configs" / "data_sources.yaml"),
            "selector_source_sha256": _sha256_file(Path(__file__)),
            "training_partition_sha256": _sha256_file(training_path),
            "heldout_partition_sha256": _sha256_file(heldout_path),
            "software": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "scikit_learn": sklearn_version,
            },
            "training": {
                "seed": seed,
                "training_episode_count": len(training),
                "heldout_episode_count": len(heldout),
                "model_selection_used_heldout": False,
                "scaler_fit_partition": "training episodes only",
            },
            "artifact_hashes": {
                "training_data_json": _sha256_file(training_path),
                "heldout_data_json": _sha256_file(heldout_path),
            },
        },
        "limitations": [
            "All episodes and physical/economic inputs are synthetic assumptions, not measured campus data.",
            "The rule-based adaptive selector is evaluated with checkpoint-free baseline proxies for its four MPC candidate IDs.",
            "This is supervised contextual policy selection, not gradient-based MAML or RL-squared.",
            "Regret is the signed episode cost difference from the best fixed single controller; a negative adaptive-selector value means it beat every fixed baseline on that episode.",
        ],
    }
    summary_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    provenance_path.write_text(json.dumps({
        "summary_sha256": _sha256_file(summary_path),
        "training_data_sha256": _sha256_file(training_path),
        "heldout_data_sha256": _sha256_file(heldout_path),
        "created_at_utc": result["experiment"]["created_at_utc"],
    }, indent=2) + "\n", encoding="utf-8")
    return result
if __name__ == "__main__":
    print(json.dumps(run_meta_selector_experiment(), indent=2, allow_nan=False))
