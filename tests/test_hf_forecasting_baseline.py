import numpy as np

from src.forecasting.hf_baseline import _windows, chronological_segments


def test_hf_baseline_partitions_are_ordered_and_windows_stay_inside_them():
    values = np.arange(100, dtype=np.float32)
    train, validation, test = chronological_segments(values)

    assert train[-1] < validation[0] < validation[-1] < test[0]
    x, y = _windows(validation, context_length=4, prediction_length=3, stride=3)
    assert x.shape == (3, 4)
    assert y.shape == (3, 3)
    assert x[0, -1] < y[0, 0]
    assert y[-1, -1] < validation[-1]
