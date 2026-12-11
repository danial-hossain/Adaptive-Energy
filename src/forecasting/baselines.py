"""Forecasting baselines for causal physical power histories and tree models.

Inputs contain only observations available at the forecast origin. The time
axis is replaced by the requested forecast horizon; every other dimension
(batch, node, target) is preserved. Values and returned predictions use the
same physical unit, normally kW.
"""

from collections.abc import Mapping
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
import yaml


ROOT = Path(__file__).resolve().parents[2]
TREE_BASELINE_CONFIG = ROOT / "configs" / "tree_baselines.yaml"
TREE_BASELINE_RESULTS = ROOT / "results" / "forecasting" / "tree_baselines.json"


class TreeBaselineError(ValueError):
    """Invalid tree-baseline configuration, partition, or artifact."""


class ForecastingBaselineError(ValueError):
    """Invalid history, forecast horizon, or seasonal context."""


def _validate_history(
    history: ArrayLike, time_axis: int
) -> tuple[NDArray[np.float64], int]:
    values = np.asarray(history)
    if values.ndim == 0:
        raise ForecastingBaselineError("history must include a time dimension.")
    if not np.issubdtype(values.dtype, np.number) or np.issubdtype(
        values.dtype, np.complexfloating
    ):
        raise ForecastingBaselineError("history must contain real numeric values.")
    if not np.isfinite(values).all():
        raise ForecastingBaselineError("history must contain only finite observations.")
    if isinstance(time_axis, bool) or not isinstance(time_axis, (int, np.integer)):
        raise ForecastingBaselineError("time_axis must be an integer dimension.")
    axis = int(time_axis)
    if axis < 0:
        axis += values.ndim
    if axis < 0 or axis >= values.ndim:
        raise ForecastingBaselineError(
            f"time_axis {time_axis} is invalid for {values.ndim}-D history."
        )
    if values.shape[axis] < 1:
        raise ForecastingBaselineError("history must contain at least one observation.")
    return values.astype(np.float64, copy=False), axis


def _validate_horizon(horizon: int) -> int:
    if (
        isinstance(horizon, bool)
        or not isinstance(horizon, (int, np.integer))
        or horizon < 1
    ):
        raise ForecastingBaselineError("horizon must be a positive integer.")
    return int(horizon)


def persistence_forecast(
    history: ArrayLike, horizon: int, *, time_axis: int = 0
) -> NDArray[np.float64]:
    """Repeat the last observed value for every step of the forecast horizon."""
    values, axis = _validate_history(history, time_axis)
    steps = _validate_horizon(horizon)
    last = np.take(values, [-1], axis=axis)
    return np.repeat(last, steps, axis=axis)


def seasonal_persistence_forecast(
    history: ArrayLike,
    horizon: int,
    *,
    time_axis: int = 0,
    season_period: int = 24,
) -> NDArray[np.float64]:
    """Repeat the latest complete seasonal cycle for the requested horizon.

    For hourly data the default period is 24, so each forecast hour uses the
    observation from the corresponding hour of the latest complete day. A
    complete cycle is required; incomplete context is rejected explicitly.
    """
    values, axis = _validate_history(history, time_axis)
    steps = _validate_horizon(horizon)
    if (
        isinstance(season_period, bool)
        or not isinstance(season_period, (int, np.integer))
        or season_period < 1
    ):
        raise ForecastingBaselineError("season_period must be a positive integer.")
    period = int(season_period)
    observed = values.shape[axis]
    if observed < period:
        raise ForecastingBaselineError(
            f"Seasonal persistence requires at least {period} observations; "
            f"received {observed}."
        )
    indices = observed - period + (np.arange(steps) % period)
    return np.take(values, indices, axis=axis)


def historical_average_forecast(
    history: ArrayLike, horizon: int, *, time_axis: int = 0
) -> NDArray[np.float64]:
    """Repeat the mean of observations supplied from before the forecast origin."""
    values, axis = _validate_history(history, time_axis)
    steps = _validate_horizon(horizon)
    average = np.mean(values, axis=axis, keepdims=True)
    return np.repeat(average, steps, axis=axis)


def load_tree_baseline_config(path: str | Path = TREE_BASELINE_CONFIG) -> dict[str, Any]:
    try:
        config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise TreeBaselineError(f"Cannot load tree-baseline configuration: {exc}") from exc
    if not isinstance(config, dict) or config.get("version") != 1:
        raise TreeBaselineError("Tree-baseline configuration requires version: 1.")
    if (
        isinstance(config.get("seed"), bool)
        or not isinstance(config.get("seed"), int)
        or config["seed"] < 0
    ):
        raise TreeBaselineError("seed must be a nonnegative integer.")
    models = config.get("models")
    if not isinstance(models, dict) or set(models) != {"random_forest", "xgboost"}:
        raise TreeBaselineError("Configure exactly random_forest and xgboost models.")
    accepted = {
        "random_forest": {"n_estimators", "max_depth", "max_features", "min_samples_leaf"},
        "xgboost": {"n_estimators", "max_depth", "learning_rate"},
    }
    for model_name, candidates in models.items():
        if not isinstance(candidates, list) or not candidates:
            raise TreeBaselineError(f"{model_name} requires at least one candidate.")
        for candidate in candidates:
            if not isinstance(candidate, dict) or set(candidate) - accepted[model_name]:
                raise TreeBaselineError(f"{model_name} has unknown candidate parameters.")
            if (
                isinstance(candidate.get("n_estimators"), bool)
                or not isinstance(candidate.get("n_estimators"), int)
                or candidate["n_estimators"] < 1
            ):
                raise TreeBaselineError(f"{model_name}.n_estimators must be positive.")
            if (
                isinstance(candidate.get("max_depth"), bool)
                or not isinstance(candidate.get("max_depth"), int)
                or candidate["max_depth"] < 1
            ):
                raise TreeBaselineError(f"{model_name}.max_depth must be positive.")
            if model_name == "random_forest":
                max_features = candidate.get("max_features")
                leaf_size = candidate.get("min_samples_leaf")
                if (
                    isinstance(max_features, bool)
                    or not isinstance(max_features, (int, float))
                    or not 0 < max_features <= 1
                    or isinstance(leaf_size, bool)
                    or not isinstance(leaf_size, int)
                    or leaf_size < 1
                ):
                    raise TreeBaselineError("Invalid RandomForest max_features or min_samples_leaf.")
            else:
                learning_rate = candidate.get("learning_rate")
                if (
                    isinstance(learning_rate, bool)
                    or not isinstance(learning_rate, (int, float))
                    or not math.isfinite(learning_rate)
                    or not 0 < learning_rate <= 1
                ):
                    raise TreeBaselineError("XGBoost learning_rate must be in (0, 1].")
    return deepcopy(config)


def _partition_loader(loaders: Any, partition: str):
    try:
        loader = loaders[partition] if isinstance(loaders, Mapping) else getattr(loaders, partition)
        dataset = loader.dataset
    except (AttributeError, KeyError, TypeError) as exc:
        raise TreeBaselineError(f"Missing {partition} forecasting data loader.") from exc
    if getattr(dataset, "partition", None) != partition:
        raise TreeBaselineError(f"Expected {partition} data, received another partition.")
    return loader, dataset


def _numpy(value: Any) -> np.ndarray:
    if hasattr(value, "detach"):
        value = value.detach().cpu().numpy()
    return np.asarray(value)


def _collect_tree_partition(loader: Any, dataset: Any, partition: str) -> dict[str, Any]:
    if len(dataset) < 1:
        raise TreeBaselineError(f"{partition} partition contains no windows.")
    samples = [dataset[index] for index in range(len(dataset))]
    try:
        histories = np.stack([_numpy(sample["X"]) for sample in samples])
        global_history = np.stack([_numpy(sample["global_X"]) for sample in samples])
        targets = np.stack([_numpy(sample["y"]) for sample in samples])
        masks = [_numpy(sample["target_mask"]) for sample in samples]
    except (KeyError, TypeError, ValueError) as exc:
        raise TreeBaselineError(f"Cannot read the {partition} masked sequence contract: {exc}") from exc
    mask = masks[0]
    if (
        histories.ndim != 4
        or global_history.ndim != 3
        or targets.ndim != 4
        or mask.dtype != np.bool_
        or mask.ndim != 2
        or mask.shape[1] != 1
        or any(not np.array_equal(mask, candidate) for candidate in masks[1:])
    ):
        raise TreeBaselineError(f"{partition} inputs, targets, or target mask are malformed.")
    if (
        histories.shape[0] != targets.shape[0]
        or global_history.shape[:2] != histories.shape[:2]
        or histories.shape[2] != targets.shape[2]
        or histories.shape[2] != mask.shape[0]
        or histories.shape[3] != 1
        or targets.shape[3] != 1
    ):
        raise TreeBaselineError(f"{partition} input and target dimensions do not align.")
    if not np.isfinite(histories).all() or not np.isfinite(global_history).all():
        raise TreeBaselineError(f"{partition} inputs contain non-finite values.")
    if not np.isfinite(targets).all():
        raise TreeBaselineError(f"{partition} targets contain non-finite values.")
    if mask.sum() < 1:
        raise TreeBaselineError(f"{partition} has no valid target nodes.")

    features = np.concatenate(
        [
            histories.reshape(histories.shape[0], -1),
            global_history.reshape(global_history.shape[0], -1),
        ],
        axis=1,
    ).astype(np.float32, copy=False)
    if not np.isfinite(features).all():
        raise TreeBaselineError(f"{partition} tree features contain non-finite values.")
    return {
        "features": features,
        "targets": targets.astype(np.float32, copy=False),
        "mask": mask,
        "dataset": dataset,
        "loader": loader,
    }


def _make_tree_estimator(model_name: str, parameters: Mapping[str, Any], seed: int):
    if model_name == "random_forest":
        from sklearn.ensemble import RandomForestRegressor

        return RandomForestRegressor(
            **parameters,
            random_state=seed,
            n_jobs=1,
        )
    if model_name == "xgboost":
        from xgboost import XGBRegressor

        return XGBRegressor(
            **parameters,
            objective="reg:squarederror",
            tree_method="hist",
            multi_strategy="multi_output_tree",
            random_state=seed,
            n_jobs=1,
            verbosity=0,
        )
    raise TreeBaselineError(f"Unsupported tree model {model_name!r}.")


def _tree_predictions(
    model: Any,
    features: np.ndarray,
    targets: np.ndarray,
    target_nodes: list[int],
) -> np.ndarray:
    predictions = np.zeros(targets.shape, dtype=np.float32)
    expected_shape = (features.shape[0], targets.shape[1] * len(target_nodes))
    values = np.asarray(model.predict(features), dtype=np.float32)
    if values.shape != expected_shape:
        raise TreeBaselineError(
            f"Tree output shape {values.shape} does not match the masked target contract."
        )
    if not np.isfinite(values).all():
        raise TreeBaselineError("Tree model produced non-finite predictions.")
    values = values.reshape(features.shape[0], targets.shape[1], len(target_nodes))
    for target_index, node_index in enumerate(target_nodes):
        predictions[:, :, node_index, 0] = values[:, :, target_index]
    return predictions


def _masked_tree_metrics(
    predictions: np.ndarray, targets: np.ndarray, mask: np.ndarray
) -> dict[str, float | int]:
    from src.forecasting.metrics import forecast_metrics

    try:
        values = forecast_metrics(predictions, targets, mask=mask)
    except ValueError as exc:
        raise TreeBaselineError(f"Cannot score masked tree predictions: {exc}") from exc
    valid_count = int(np.broadcast_to(mask, targets.shape).sum())
    return {
        "valid_observation_count": valid_count,
        "mae_kw": float(values["mae"]),
        "rmse_kw": float(values["rmse"]),
    }


def run_tree_baselines(
    loaders: Any,
    *,
    config: Mapping[str, Any] | None = None,
    data_provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Fit on train, select each tree's parameters on validation, and test once.

    Only train and validation samples are materialized during selection. Test
    samples are read after each algorithm's selected model is frozen.
    """
    settings = load_tree_baseline_config() if config is None else deepcopy(dict(config))
    if settings.get("version") != 1 or not isinstance(settings.get("models"), Mapping):
        raise TreeBaselineError("Invalid tree-baseline configuration.")
    seed = settings.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise TreeBaselineError("seed must be a nonnegative integer.")

    train_loader, train_dataset = _partition_loader(loaders, "train")
    validation_loader, validation_dataset = _partition_loader(loaders, "validation")
    node_order = tuple(getattr(train_dataset, "node_order", ()))
    if (
        not node_order
        or tuple(getattr(validation_dataset, "node_order", ())) != node_order
    ):
        raise TreeBaselineError("Train and validation must preserve the same graph node order.")

    train = _collect_tree_partition(train_loader, train_dataset, "train")
    validation = _collect_tree_partition(validation_loader, validation_dataset, "validation")
    if not np.array_equal(train["mask"], validation["mask"]):
        raise TreeBaselineError("Train and validation target masks differ.")
    target_nodes = np.flatnonzero(train["mask"][:, 0]).tolist()
    if not target_nodes:
        raise TreeBaselineError("No unmasked target nodes are available.")

    selected_models = {}
    model_results = {}
    for model_name in ("random_forest", "xgboost"):
        candidates = settings["models"].get(model_name)
        if not isinstance(candidates, list) or not candidates:
            raise TreeBaselineError(f"{model_name} requires validation candidates.")
        candidate_results = []
        best_key = None
        best_model = None
        best_parameters = None
        train_targets = train["targets"][:, :, target_nodes, 0].reshape(
            train["features"].shape[0], -1
        )
        for candidate_index, parameters in enumerate(candidates):
            estimator = _make_tree_estimator(model_name, parameters, seed)
            estimator.fit(train["features"], train_targets)
            predicted = _tree_predictions(
                estimator,
                validation["features"],
                validation["targets"],
                target_nodes,
            )
            metrics = _masked_tree_metrics(
                predicted, validation["targets"], validation["mask"]
            )
            candidate_results.append({
                "candidate_index": candidate_index,
                "parameters": dict(parameters),
                "metrics": metrics,
            })
            selection_key = (metrics["rmse_kw"], metrics["mae_kw"], candidate_index)
            if best_key is None or selection_key < best_key:
                best_key = selection_key
                best_model = estimator
                best_parameters = dict(parameters)
        selected_models[model_name] = best_model
        model_results[model_name] = {
            "selected_parameters": best_parameters,
            "selection_partition": "validation",
            "validation_metrics": candidate_results[best_key[2]]["metrics"],
            "validation_candidates": candidate_results,
        }

    test_loader, test_dataset = _partition_loader(loaders, "test")
    if tuple(getattr(test_dataset, "node_order", ())) != node_order:
        raise TreeBaselineError("Test node order differs from train and validation.")
    test = _collect_tree_partition(test_loader, test_dataset, "test")
    if not np.array_equal(train["mask"], test["mask"]):
        raise TreeBaselineError("Train and test target masks differ.")
    for model_name, model in selected_models.items():
        predicted = _tree_predictions(
            model, test["features"], test["targets"], target_nodes
        )
        model_results[model_name]["test_metrics"] = _masked_tree_metrics(
            predicted, test["targets"], test["mask"]
        )

    ranking = sorted(
        (
            {
                "model": model_name,
                "test_rmse_kw": values["test_metrics"]["rmse_kw"],
                "test_mae_kw": values["test_metrics"]["mae_kw"],
            }
            for model_name, values in model_results.items()
        ),
        key=lambda item: (item["test_rmse_kw"], item["test_mae_kw"], item["model"]),
    )
    for rank, item in enumerate(ranking, start=1):
        item["rank"] = rank
    train_metadata = getattr(train_dataset, "metadata", {})
    split_boundaries = {
        partition: getattr(dataset, "metadata", {}).get("boundaries")
        for partition, dataset in (
            ("train", train_dataset),
            ("validation", validation_dataset),
            ("test", test_dataset),
        )
    }
    provenance = dict(data_provenance or {})
    source_metadata = train_metadata.get("source_metadata", {})
    origins = {
        metadata.get("origin")
        for metadata in source_metadata.values()
        if isinstance(metadata, Mapping)
    }
    synthetic = bool(provenance.get("synthetic", False) or origins & {"synthetic", "simulated"})
    try:
        from importlib.metadata import PackageNotFoundError, version

        software = {
            "scikit_learn": version("scikit-learn"),
            "xgboost": version("xgboost"),
        }
    except (ImportError, PackageNotFoundError) as exc:
        raise TreeBaselineError(f"Cannot record tree library versions: {exc}") from exc
    config_sha256 = hashlib.sha256(
        json.dumps(settings, sort_keys=True, allow_nan=False).encode("utf-8")
    ).hexdigest()
    return {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": provenance.get("source", "verified forecasting split bundle"),
        "synthetic": synthetic,
        "seed": seed,
        "training_config": settings,
        "configuration_sha256": config_sha256,
        "data_provenance": provenance,
        "split_boundaries_utc": split_boundaries,
        "window_counts": {
            "train": len(train_dataset),
            "validation": len(validation_dataset),
            "test": len(test_dataset),
        },
        "target_nodes": [node_order[index] for index in target_nodes],
        "target_mask": train["mask"][:, 0].tolist(),
        "input_features": [
            "all-node train-scaled historical power",
            "train-scaled global weather history",
        ],
        "selection_partition": "validation",
        "test_used_for_selection": False,
        "test_evaluation_count_per_model": 1,
        "ranking_metric": "test_rmse_kw",
        "ranking": ranking,
        "models": model_results,
        "software_versions": software,
    }


def save_tree_baseline_results(
    results: Mapping[str, Any],
    path: str | Path = TREE_BASELINE_RESULTS,
) -> dict[str, str]:
    """Create the JSON result artifact without overwriting an earlier run."""
    destination = Path(path)
    if not isinstance(results, Mapping) or results.get("schema_version") != 1:
        raise TreeBaselineError("Tree-baseline results have an unsupported schema.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(results, indent=2, allow_nan=False) + "\n"
    try:
        with destination.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    except FileExistsError:
        raise TreeBaselineError(f"Refusing to overwrite tree-baseline results: {destination}.")
    except OSError:
        destination.unlink(missing_ok=True)
        raise
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    return {"path": str(destination), "sha256": digest}


def load_tree_baseline_results(
    path: str | Path = TREE_BASELINE_RESULTS,
) -> dict[str, Any] | None:
    """Read and validate the saved tree-baseline result artifact, if present."""
    source = Path(path)
    if not source.is_file():
        return None
    try:
        result = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TreeBaselineError(f"Cannot read tree-baseline results: {exc}") from exc
    if (
        not isinstance(result, dict)
        or result.get("schema_version") != 1
        or not isinstance(result.get("ranking"), list)
        or not isinstance(result.get("models"), Mapping)
        or result.get("selection_partition") != "validation"
        or result.get("test_used_for_selection") is not False
    ):
        raise TreeBaselineError("Tree-baseline result artifact violates its schema or selection policy.")
    return result
