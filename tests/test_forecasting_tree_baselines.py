import json
from types import SimpleNamespace

import numpy as np
import pytest

from src.forecasting import baselines
from scripts import run_tree_baselines


class TinyDataset:
    node_order = ("target", "masked")
    metadata = {"boundaries": {"start": "2026-01-01T00:00:00Z"}}
    target_mask = np.array([[True], [False]], dtype=bool)

    def __init__(self, partition, events):
        self.partition = partition
        self.events = events

    def __len__(self):
        return 2

    def __getitem__(self, index):
        if self.partition == "test":
            selected = sum(event == "validation_predict" for event in self.events)
            assert selected == 4
            self.events.append("test_read")
        return {
            "X": np.full((2, 2, 1), index + 1, dtype=np.float32),
            "global_X": np.full((2, 1), 0.5, dtype=np.float32),
            "y": np.full((2, 2, 1), index + 2, dtype=np.float32),
            "target_mask": self.target_mask,
        }


class TinyEstimator:
    def __init__(self, events):
        self.events = events

    def fit(self, features, targets):
        self.value = np.mean(targets, axis=0)
        self.events.append("fit")
        return self

    def predict(self, features):
        self.events.append(
            "validation_predict" if "test_read" not in self.events else "test_predict"
        )
        return np.tile(self.value, (features.shape[0], 1))


def tiny_loaders():
    events = []
    return {
        partition: type("Loader", (), {"dataset": TinyDataset(partition, events)})()
        for partition in ("train", "validation", "test")
    }, events


def test_tree_models_select_on_validation_and_test_only_after_selection(monkeypatch):
    loaders, events = tiny_loaders()
    monkeypatch.setattr(
        baselines,
        "_make_tree_estimator",
        lambda model, parameters, seed: TinyEstimator(events),
    )
    config = baselines.load_tree_baseline_config()
    config["models"] = {
        "random_forest": [{"n_estimators": 1}, {"n_estimators": 2}],
        "xgboost": [{"n_estimators": 1}, {"n_estimators": 2}],
    }

    result = baselines.run_tree_baselines(loaders, config=config)

    assert result["selection_partition"] == "validation"
    assert result["test_used_for_selection"] is False
    assert result["test_evaluation_count_per_model"] == 1
    assert events.index("test_read") > max(
        index for index, event in enumerate(events) if event == "validation_predict"
    )
    assert {item["model"] for item in result["ranking"]} == {"random_forest", "xgboost"}


def test_experiment_defers_test_partition_preparation(monkeypatch):
    created = []

    class Dataset:
        def __init__(self, partition, expected_partition):
            assert expected_partition == "test"
            self.partition = partition

    def prepare_test():
        created.append(True)
        return {
            "metadata": {
                "partition": "test",
                "boundaries": {"start": "2026-01-03T00:00:00Z"},
            },
        }

    monkeypatch.setattr(run_tree_baselines, "ForecastingDataset", Dataset)
    monkeypatch.setattr(
        run_tree_baselines,
        "DataLoader",
        lambda dataset, **kwargs: dataset,
    )
    provenance = {}
    loaders = run_tree_baselines._LazyTestLoader(
        SimpleNamespace(train=object(), validation=object()),
        prepare_test,
        8,
        provenance,
        {},
        "preprocessing-hash",
    )

    assert created == []
    assert loaders.test.partition["metadata"]["partition"] == "test"
    assert created == [True]
    assert provenance["split_sha256"]["test"]


def test_tree_baseline_artifact_refuses_overwrite(tmp_path):
    path = tmp_path / "tree_baselines.json"
    result = {
        "schema_version": 1,
        "ranking": [],
        "models": {},
        "selection_partition": "validation",
        "test_used_for_selection": False,
    }
    baselines.save_tree_baseline_results(result, path)
    original = path.read_text(encoding="utf-8")
    with pytest.raises(baselines.TreeBaselineError, match="overwrite"):
        baselines.save_tree_baseline_results(result, path)
    assert path.read_text(encoding="utf-8") == original
    assert json.loads(path.read_text(encoding="utf-8")) == result


def test_tree_baseline_loader_rejects_artifact_that_used_test_for_selection(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text(
        json.dumps({
            "schema_version": 1,
            "ranking": [],
            "models": {},
            "selection_partition": "test",
            "test_used_for_selection": True,
        }),
        encoding="utf-8",
    )
    with pytest.raises(baselines.TreeBaselineError, match="selection policy"):
        baselines.load_tree_baseline_results(path)


def test_mcp_forecast_exposes_saved_tree_baseline(monkeypatch, tmp_path):
    from src.assistant import mcp_server

    artifact_dir = tmp_path / "results" / "forecasting"
    artifact_dir.mkdir(parents=True)
    (artifact_dir / "tree_baselines.json").write_text(
        json.dumps({
            "schema_version": 1,
            "synthetic": True,
            "selection_partition": "validation",
            "test_used_for_selection": False,
            "ranking_metric": "test_rmse_kw",
            "ranking": [{"model": "random_forest", "rank": 1}],
            "models": {
                "random_forest": {
                    "selected_parameters": {"n_estimators": 16},
                    "validation_metrics": {"rmse_kw": 1.0},
                    "test_metrics": {"rmse_kw": 2.0},
                },
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(mcp_server, "ROOT", tmp_path)

    result = mcp_server.get_forecast()

    assert result["data"]["tree_baselines"]["synthetic"] is True
    assert result["data"]["tree_baselines"]["ranking"][0]["model"] == "random_forest"
