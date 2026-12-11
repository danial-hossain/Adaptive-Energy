"""Use OPSD country series with the shared split, scaler, and tree baseline code."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json

import numpy as np
import pandas as pd

from src.data.graph_builder import load_forecasting_config
from src.data.splitting import ENTITY, build_windows, load_split_config, split_datasets


class OPSDForecastingError(ValueError):
    """OPSD time series cannot satisfy the shared forecasting contract."""


class _PartitionDataset:
    def __init__(self, partition, windows, node_order, metadata):
        self.partition = partition
        self.node_order = tuple(node_order)
        self.metadata = metadata
        self._windows = windows

    def __len__(self):
        return len(self._windows["X"])

    def __getitem__(self, index):
        if isinstance(index, bool) or not isinstance(index, (int, np.integer)):
            raise TypeError("OPSD tree dataset indices must be integers.")
        index = int(index)
        if index < 0:
            index += len(self)
        if index < 0 or index >= len(self):
            raise IndexError("OPSD tree dataset index out of range.")
        return {
            "X": self._windows["X"][index],
            "global_X": self._windows["global_X"][index],
            "y": self._windows["y"][index],
            "target_mask": self._windows["target_mask"],
            "input_timestamps": self._windows["input_timestamps"][index],
            "target_timestamps": self._windows["target_timestamps"][index],
        }


class _PartitionLoader:
    def __init__(self, dataset):
        self.dataset = dataset


def _assemble_partition(partition_sources, partition, sequence_config):
    if not partition_sources:
        raise OPSDForecastingError(f"OPSD {partition} split contains no sources.")
    source_windows = []
    node_order = []
    source_metadata = {}
    boundaries = None
    expected_times = None
    lookback = sequence_config["lookback_hours"]
    horizon = sequence_config["horizon_hours"]
    stride = sequence_config["stride_hours"]
    for source in partition_sources:
        kind = source["record_type"]
        target = {
            "demand": "building_load_kw",
            "generation": "available_generation_kw",
        }.get(kind)
        if target is None:
            raise OPSDForecastingError(f"Unexpected OPSD forecasting source type: {kind}.")
        entity_column = ENTITY[kind]
        entities = source["data"][entity_column].drop_duplicates().tolist()
        if len(entities) != 1:
            raise OPSDForecastingError("Each OPSD forecasting source must contain exactly one entity.")
        entity = str(entities[0])
        node_order.append(entity)
        windows = build_windows(
            source,
            features=[target + "_scaled"],
            target=target,
            lookback=lookback,
            horizon=horizon,
        )
        if not windows:
            raise OPSDForecastingError(
                f"OPSD {partition} split is too short for {lookback}-hour inputs "
                f"and {horizon}-hour targets."
            )
        source_windows.append(windows)
        split = source["metadata"]["split"]
        if boundaries is None:
            boundaries = deepcopy(split["boundaries"])
            expected_times = [
                (window["input_timestamps"], window["target_timestamps"])
                for window in windows
            ]
        elif split["boundaries"] != boundaries:
            raise OPSDForecastingError("OPSD sources do not share identical split boundaries.")
        elif expected_times != [
            (window["input_timestamps"], window["target_timestamps"])
            for window in windows
        ]:
            raise OPSDForecastingError("OPSD source windows are not aligned in time.")
        source_metadata[source["source_id"]] = deepcopy(source["metadata"])

    sample_count = len(source_windows[0])
    histories = []
    targets = []
    for windows in source_windows:
        histories.append(
            np.stack([window["inputs"][:, 0] for window in windows]).astype(
                np.float32, copy=False
            )
        )
        targets.append(
            np.stack([window["targets"] for window in windows]).astype(
                np.float32, copy=False
            )
        )
    x = np.stack(histories, axis=2)[..., None]
    y = np.stack(targets, axis=2)[..., None]
    timestamps = source_windows[0]
    input_timestamps = np.asarray(
        [
            pd.to_datetime(window["input_timestamps"], utc=True)
            .tz_localize(None)
            .to_numpy(dtype="datetime64[ns]")
            for window in timestamps
        ]
    )
    target_timestamps = np.asarray(
        [
            pd.to_datetime(window["target_timestamps"], utc=True)
            .tz_localize(None)
            .to_numpy(dtype="datetime64[ns]")
            for window in timestamps
        ]
    )
    windows = {
        "X": x,
        "global_X": np.empty((sample_count, lookback, 0), dtype=np.float32),
        "y": y,
        "target_mask": np.ones((len(node_order), 1), dtype=bool),
        "input_timestamps": input_timestamps,
        "target_timestamps": target_timestamps,
    }
    return _PartitionDataset(
        partition,
        windows,
        node_order,
        {
            "partition": partition,
            "boundaries": boundaries,
            "source_metadata": source_metadata,
            "lookback_hours": lookback,
            "horizon_hours": horizon,
            "stride_hours": stride,
            "target_unit": "kW",
            "preprocessing": "src.data.splitting train-fitted per-source/entity standard scaling",
        },
    )


def build_opsd_tree_loaders(dataset: dict):
    """Split OPSD chronologically, fit scaling on train, and preserve masked targets."""
    from src.data.opsd import canonical_opsd_sources

    provenance = dataset.get("provenance") if isinstance(dataset, dict) else None
    if not isinstance(provenance, dict) or not isinstance(provenance.get("synthetic"), bool):
        raise OPSDForecastingError("OPSD provenance must explicitly identify synthetic data.")
    sources = canonical_opsd_sources(dataset)
    split = split_datasets(sources, load_split_config())
    sequence_config = load_forecasting_config()
    partitions = {
        name: _assemble_partition(
            split["partitions"][name],
            name,
            sequence_config,
        )
        for name in ("train", "validation", "test")
    }
    split_config_hash = hashlib.sha256(
        json.dumps(split["preprocessing"]["config"], sort_keys=True).encode("utf-8")
    ).hexdigest()
    source_data_hashes = {
        source["source_id"]: hashlib.sha256(
            source["data"].to_csv(
                index=False,
                float_format="%.17g",
                lineterminator="\n",
            ).encode("utf-8")
        ).hexdigest()
        for source in sources
    }
    experiment_provenance = {
        "source": (
            "synthetic OPSD-format fixture"
            if provenance["synthetic"]
            else "Open Power System Data country-level hourly profiles"
        ),
        "synthetic": provenance["synthetic"],
        "country_scope": provenance["country_scope"],
        "version": provenance["version"],
        "source_url": provenance["source_url"],
        "source_sha256": provenance["sha256"],
        "split_fractions": load_split_config()["fractions"],
        "split_config_sha256": split_config_hash,
        "source_data_sha256": source_data_hashes,
        "preprocessing_fitted_on": "train",
        "selection_partition": "validation",
        "test_used_for_selection": False,
    }
    return (
        {name: _PartitionLoader(value) for name, value in partitions.items()},
        experiment_provenance,
    )
