import numpy as np

from src.data.opsd import load_opsd
from src.forecasting.opsd import build_opsd_tree_loaders


def test_opsd_tree_loaders_reuse_chronological_split_and_mask_contract():
    dataset = load_opsd(allow_synthetic_fixture=True)
    loaders, provenance = build_opsd_tree_loaders(dataset)

    train = loaders["train"].dataset
    validation = loaders["validation"].dataset
    test = loaders["test"].dataset
    sample = train[0]

    assert provenance["synthetic"] is True
    assert train.partition == "train"
    assert validation.partition == "validation"
    assert test.partition == "test"
    assert train.node_order == (
        "DE_COUNTRY_LOAD",
        "DE_SOLAR_ACTUAL",
        "DE_WIND_ACTUAL",
    )
    assert sample["X"].shape == (24, 3, 1)
    assert sample["y"].shape == (24, 3, 1)
    assert sample["global_X"].shape == (24, 0)
    assert sample["target_mask"].dtype == np.bool_
    assert sample["target_mask"].shape == (3, 1)
    assert max(train._windows["target_timestamps"][:, -1]) < min(
        validation._windows["input_timestamps"][:, 0]
    )
    assert max(validation._windows["target_timestamps"][:, -1]) < min(
        test._windows["input_timestamps"][:, 0]
    )
    assert all(
        item["split"]["fitted_on"] == "train"
        for item in train.metadata["source_metadata"].values()
    )
