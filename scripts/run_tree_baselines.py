"""Fit, select, and evaluate tree baselines on verified forecasting splits.

If the standard Part 2 split bundle is absent, a new synthetic scenario is
generated in memory, split chronologically, and labelled synthetic.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from torch.utils.data import DataLoader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.graph_builder import load_forecasting_config
from src.data.sequences import prepare_sequences
from src.data.splitting import load_split_config, split_datasets
from src.data.synthetic import generate_synthetic, load_scenario
from src.forecasting.dataloader import ForecastingDataset
from src.forecasting.baselines import (
    ROOT,
    load_tree_baseline_config,
    run_tree_baselines,
    save_tree_baseline_results,
)
from src.forecasting.dataloader import (
    build_forecasting_train_validation_dataloaders,
    load_partition_sources,
)


DEFAULT_SPLIT_ROOT = ROOT / "data" / "processed" / "splits_hypothetical_campus_v1"


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


class _LazyTestLoader:
    def __init__(
        self,
        train_validation,
        test_partition_factory,
        batch_size: int,
        provenance: dict,
        source_hashes: dict[str, str],
        preprocessing_hash: str,
    ) -> None:
        self.train = train_validation.train
        self.validation = train_validation.validation
        self._test_partition_factory = test_partition_factory
        self._batch_size = batch_size
        self._provenance = provenance
        self._source_hashes = source_hashes
        self._preprocessing_hash = preprocessing_hash
        self._test = None

    @property
    def test(self):
        if self._test is None:
            partition = self._test_partition_factory()
            dataset = ForecastingDataset(partition, expected_partition="test")
            self._test = DataLoader(
                dataset,
                batch_size=self._batch_size,
                shuffle=False,
                generator=None,
                num_workers=0,
                drop_last=False,
            )
            payload = {
                "partition": "test",
                "boundary": partition["metadata"]["boundaries"],
                "source_hashes": self._source_hashes,
                "preprocessing_hash": self._preprocessing_hash,
            }
            self._provenance.setdefault("split_sha256", {})["test"] = _sha256(
                json.dumps(payload, sort_keys=True, allow_nan=False).encode("utf-8")
            )
        return self._test


def _synthetic_loaders(batch_size: int, config: dict) -> tuple[object, dict]:
    scenario = load_scenario()
    with tempfile.TemporaryDirectory(prefix="adaptive-energy-tree-baselines-") as temp_dir:
        generated = generate_synthetic(
            scenario,
            sources_path=ROOT / "configs" / "data_sources.yaml",
            processed_root=Path(temp_dir) / "processed",
        )
    if not generated["sources"]:
        raise RuntimeError("Could not build a complete synthetic forecasting dataset.")
    source_hashes = {}
    for source in generated["sources"]:
        source_hashes[source["source_id"]] = _sha256(
            source["data"].to_csv(
                index=False,
                float_format="%.17g",
                lineterminator="\n",
            ).encode("utf-8")
        )
    split = split_datasets(generated["sources"], load_split_config())
    sequence_config = load_forecasting_config()
    partitions = {
        name: prepare_sequences(split["partitions"][name], sequence_config)
        for name in ("train", "validation")
    }
    loaders = build_forecasting_train_validation_dataloaders(
        partitions,
        batch_size=batch_size,
        seed=config["seed"],
    )
    preprocessing_hash = _sha256(
        json.dumps(split["preprocessing"], sort_keys=True, allow_nan=False).encode("utf-8")
    )
    split_hashes = {}
    for name in ("train", "validation"):
        payload = {
            "partition": name,
            "boundary": partitions[name]["metadata"]["boundaries"],
            "source_hashes": source_hashes,
            "preprocessing_hash": preprocessing_hash,
        }
        split_hashes[name] = _sha256(
            json.dumps(payload, sort_keys=True, allow_nan=False).encode("utf-8")
        )
    provenance = {
        "synthetic": True,
        "source": "src.data.synthetic with chronological Part 2 splitting",
        "scenario_id": scenario["scenario_id"],
        "seed": scenario["seed"],
        "scenario_config_sha256": generated["report"]["config_sha256"],
        "source_data_sha256": source_hashes,
        "preprocessing_sha256": preprocessing_hash,
        "split_sha256": split_hashes,
        "split_fractions": load_split_config()["fractions"],
    }
    lazy_loaders = _LazyTestLoader(
        loaders,
        lambda: prepare_sequences(split["partitions"]["test"], sequence_config),
        batch_size,
        provenance,
        source_hashes,
        preprocessing_hash,
    )
    return lazy_loaders, provenance


def _existing_split_loaders(
    split_root: Path, batch_size: int, config: dict
) -> tuple[object, dict]:
    manifest_path = split_root / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Verified split manifest missing: {manifest_path}")
    manifest_hash = _sha256(manifest_path.read_bytes())
    sequence_config = load_forecasting_config()
    partitions = {
        name: prepare_sequences(load_partition_sources(split_root, name), sequence_config)
        for name in ("train", "validation")
    }
    loaders = build_forecasting_train_validation_dataloaders(
        partitions,
        batch_size=batch_size,
        seed=config["seed"],
    )
    source_metadata = loaders.train.dataset.metadata["source_metadata"]
    origins = {value.get("origin") for value in source_metadata.values()}
    provenance = {
        "synthetic": bool(origins & {"synthetic", "simulated"}),
        "source": "verified Part 2 split bundle",
        "split_bundle": str(split_root),
        "split_manifest_sha256": manifest_hash,
    }
    return _LazyTestLoader(
        loaders,
        lambda: prepare_sequences(
            load_partition_sources(split_root, "test"),
            sequence_config,
        ),
        batch_size,
        provenance,
        {},
        manifest_hash,
    ), provenance


def run_experiment(
    *,
    split_root: Path = DEFAULT_SPLIT_ROOT,
    output: Path = ROOT / "results" / "forecasting" / "tree_baselines.json",
    batch_size: int = 64,
) -> dict:
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer.")
    config = load_tree_baseline_config()
    if split_root.is_dir():
        loaders, provenance = _existing_split_loaders(split_root, batch_size, config)
    else:
        loaders, provenance = _synthetic_loaders(batch_size, config)
    results = run_tree_baselines(
        loaders,
        config=config,
        data_provenance=provenance,
    )
    artifact = save_tree_baseline_results(results, output)
    return {"results": results, "artifact": artifact}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split-root", type=Path, default=DEFAULT_SPLIT_ROOT)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results" / "forecasting" / "tree_baselines.json",
    )
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args(argv)
    if args.split_root != DEFAULT_SPLIT_ROOT and not args.split_root.is_dir():
        parser.error(f"Requested split bundle does not exist: {args.split_root}")
    outcome = run_experiment(
        split_root=args.split_root,
        output=args.output,
        batch_size=args.batch_size,
    )
    print(json.dumps({
        "synthetic": outcome["results"]["synthetic"],
        "ranking": outcome["results"]["ranking"],
        "artifact": outcome["artifact"],
        "selection_partition": outcome["results"]["selection_partition"],
        "test_used_for_selection": outcome["results"]["test_used_for_selection"],
    }, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
