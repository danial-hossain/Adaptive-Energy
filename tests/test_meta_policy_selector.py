import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import src.control.meta_policy_selector as meta_module
from src.control.meta_policy_selector import (
    CHECKPOINT_FREE_CONTROLLERS,
    FEATURE_NAMES,
    MetaPolicySelector,
    load_meta_selector_summary,
)


def training_rows():
    features = np.zeros((len(CHECKPOINT_FREE_CONTROLLERS), len(FEATURE_NAMES)))
    labels = list(CHECKPOINT_FREE_CONTROLLERS)
    for index in range(len(labels)):
        features[index, 0] = index * 4
        features[index, 2] = index * 0.1
    return features, labels


def test_knn_selector_fits_only_allowlisted_labels_and_predicts_controller():
    features, labels = training_rows()
    selector = MetaPolicySelector(features, labels, n_neighbors=1)
    assert selector.select_from_features(features[2]) == labels[2]


def test_selector_rejects_bad_feature_shape_and_non_allowlisted_label():
    features, labels = training_rows()
    with pytest.raises(ValueError, match="allow-listed"):
        MetaPolicySelector(features, ["unregistered"] * len(labels))
    selector = MetaPolicySelector(features, labels)
    with pytest.raises(ValueError, match="finite vector"):
        selector.select_from_features([1.0, float("nan")])


def test_controller_violations_are_recorded_instead_of_aborting(monkeypatch):
    class Controller:
        def reset(self):
            pass

        def select_action(self, observation):
            return None

    class Environment:
        def __init__(self, *args):
            self.terminated = False
            self.observation = object()
            self.cumulative_metrics = SimpleNamespace(net_operating_cost=42.5)
            self.step_metrics = []

        def reset(self):
            pass

        def step(self, action):
            self.terminated = True
            step = SimpleNamespace(violations=["soc"])
            self.step_metrics.append(step)
            return step

    monkeypatch.setattr(meta_module, "build_components", lambda *args: (None, None))
    monkeypatch.setattr(meta_module, "load_simulation_config", lambda: None)
    monkeypatch.setattr(meta_module, "load_cost_config", lambda: None)
    monkeypatch.setattr(meta_module, "MicrogridEnvironment", Environment)

    result = meta_module._run_controller(object(), Controller())

    assert result == {"cost_usd": 42.5, "violations": 1}


def test_training_data_loader_checks_feature_contract(tmp_path):
    path = tmp_path / "training_data.json"
    path.write_text(json.dumps({"feature_names": ["future"], "training_rows": []}))
    with pytest.raises(ValueError, match="feature contract"):
        MetaPolicySelector.from_training_data(path)


def test_committed_nlr_nsrdb_sample_has_hash_and_fetch_provenance():
    from src.data.nrel import SAMPLE_PATH, _sha256, load_nrel

    sample = load_nrel()
    provenance = sample["provenance"]
    assert len(sample["records"]) == 168
    assert provenance["sample_sha256"] == _sha256(SAMPLE_PATH.read_bytes())
    assert provenance["request_url_without_credentials"].startswith(
        "https://developer.nlr.gov/api/nsrdb/"
    )
    assert "api_key" not in provenance["request_url_without_credentials"]
    assert provenance["retrieved_at_utc"].endswith("+00:00")
    assert provenance["product"] == "Himawari 2016-2020 PSM v3"
    assert provenance["origin"] == "external_public_dataset"
    assert provenance["time_zone"] == "UTC"
    assert provenance["units"]["ghi"] == "W/m^2"
    assert provenance["sample_coverage_start_utc"] == "2020-01-01T00:00:00Z"
    assert provenance["sample_coverage_end_utc"] == "2020-01-07T23:00:00Z"


def test_summary_loader_rejects_unsupported_schema(tmp_path):
    path = tmp_path / "summary.json"
    path.write_text(json.dumps({"schema_version": 2}))
    with pytest.raises(ValueError, match="unsupported schema"):
        load_meta_selector_summary(path)


def test_committed_experiment_artifact_hashes_match():
    summary = load_meta_selector_summary()
    reproducibility = summary["reproducibility"]
    results_dir = Path("results") / "meta_selector"
    for artifact_key, file_name in (
        ("training_data_json", "training_data.json"),
        ("heldout_data_json", "heldout_data.json"),
    ):
        artifact = results_dir / file_name
        assert reproducibility["artifact_hashes"][artifact_key] == hashlib.sha256(
            artifact.read_bytes()
        ).hexdigest()
    summary_path = results_dir / "summary.json"
    provenance_path = results_dir / "summary.provenance.json"
    assert reproducibility["selector_source_sha256"] == hashlib.sha256(
        Path(meta_module.__file__).read_bytes()
    ).hexdigest()
    assert json.loads(provenance_path.read_text(encoding="utf-8"))["summary_sha256"] == (
        hashlib.sha256(summary_path.read_bytes()).hexdigest()
    )
    assert summary["experiment"]["synthetic_episodes"] >= 200
    assert summary["experiment"]["heldout_episodes"] == 40
