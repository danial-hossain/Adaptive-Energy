"""Optional PatchTST baseline for a single chronological univariate series."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import math

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset


@dataclass(frozen=True)
class PatchTSTBaselineResult:
    model_mae_kw: float
    model_rmse_kw: float
    seasonal_persistence_mae_kw: float
    seasonal_persistence_rmse_kw: float
    selected_epoch: int
    train_windows: int
    validation_windows: int
    test_windows: int
    train_mean_kw: float
    train_scale_kw: float


def chronological_segments(
    values: np.ndarray, train_fraction: float = 0.70, validation_fraction: float = 0.15
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Split a single ordered series without shuffling or crossing boundaries."""
    series = np.asarray(values, dtype=np.float32)
    if series.ndim != 1 or series.size < 3 or not np.isfinite(series).all():
        raise ValueError("values must be a finite one-dimensional series.")
    if (
        not math.isfinite(train_fraction)
        or not math.isfinite(validation_fraction)
        or train_fraction <= 0
        or validation_fraction <= 0
        or train_fraction + validation_fraction >= 1
    ):
        raise ValueError("Train and validation fractions must be positive and sum below one.")
    train_end = int(series.size * train_fraction)
    validation_end = train_end + int(series.size * validation_fraction)
    if min(train_end, validation_end - train_end, series.size - validation_end) < 1:
        raise ValueError("Each chronological partition must contain at least one value.")
    return series[:train_end], series[train_end:validation_end], series[validation_end:]


def _windows(
    values: np.ndarray, context_length: int, prediction_length: int, stride: int
) -> tuple[np.ndarray, np.ndarray]:
    starts = range(0, len(values) - context_length - prediction_length + 1, stride)
    pairs = [
        (values[start : start + context_length],
         values[start + context_length : start + context_length + prediction_length])
        for start in starts
    ]
    if not pairs:
        raise ValueError("Partition is too short to produce any complete forecast windows.")
    x, y = zip(*pairs)
    return np.asarray(x, dtype=np.float32), np.asarray(y, dtype=np.float32)


def evaluate_patchtst(
    values: np.ndarray,
    *,
    context_length: int = 24,
    prediction_length: int = 24,
    epochs: int = 3,
    batch_size: int = 16,
    seed: int = 42,
) -> PatchTSTBaselineResult:
    """Train/select on chronological train/validation only; evaluate test once."""
    if context_length < 2 or prediction_length < 1 or epochs < 1 or batch_size < 1:
        raise ValueError("Context, horizon, epochs, and batch size must be positive.")
    try:
        from transformers import PatchTSTConfig, PatchTSTForPrediction
    except ImportError as exc:
        raise ImportError(
            "The Hugging Face baseline is optional; install requirements-hf-forecasting.txt."
        ) from exc

    train, validation, test = chronological_segments(values)
    context, horizon = context_length, prediction_length
    train_x, train_y = _windows(train, context, horizon, horizon)
    validation_x, validation_y = _windows(validation, context, horizon, horizon)
    test_x, test_y = _windows(test, context, horizon, horizon)
    mean = float(train.mean())
    scale = float(train.std())
    if not math.isfinite(scale) or scale <= 0:
        scale = 1.0

    def normalized(array: np.ndarray) -> np.ndarray:
        return (array - mean) / scale

    torch.manual_seed(seed)
    np.random.seed(seed)
    config = PatchTSTConfig(
        context_length=context,
        prediction_length=horizon,
        num_input_channels=1,
        patch_length=min(8, context),
        patch_stride=max(1, min(4, context // 4)),
        d_model=16,
        num_attention_heads=2,
        num_hidden_layers=1,
        ffn_dim=32,
        loss="mse",
        scaling=False,
        dropout=0.0,
        attention_dropout=0.0,
        ff_dropout=0.0,
    )
    model = PatchTSTForPrediction(config).cpu()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    train_x_t = torch.from_numpy(normalized(train_x)[..., None])
    train_y_t = torch.from_numpy(normalized(train_y)[..., None])
    loader = DataLoader(
        TensorDataset(train_x_t, train_y_t),
        batch_size=batch_size,
        shuffle=True,
        generator=torch.Generator().manual_seed(seed),
    )
    val_x_t = torch.from_numpy(normalized(validation_x)[..., None])
    val_y_t = torch.from_numpy(normalized(validation_y)[..., None])
    best_loss, best_epoch, best_state = float("inf"), 0, None
    for epoch in range(1, epochs + 1):
        model.train()
        for past, future in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = model(past_values=past, future_values=future).loss
            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("PatchTST returned an invalid training loss.")
            loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            val_loss = model(past_values=val_x_t, future_values=val_y_t).loss
        if val_loss is None or not torch.isfinite(val_loss):
            raise RuntimeError("PatchTST returned an invalid validation loss.")
        if float(val_loss) < best_loss:
            best_loss, best_epoch = float(val_loss), epoch
            best_state = deepcopy(model.state_dict())
    if best_state is None:
        raise RuntimeError("PatchTST did not produce a validation-selected checkpoint.")

    model.load_state_dict(best_state)
    model.eval()
    test_x_t = torch.from_numpy(normalized(test_x)[..., None])
    with torch.no_grad():
        predictions = model(past_values=test_x_t).prediction_outputs.squeeze(-1).numpy()
    predictions = predictions * scale + mean
    seasonal = test_x.copy()
    y = test_y

    def metrics(prediction: np.ndarray) -> tuple[float, float]:
        residual = prediction - y
        return float(np.mean(np.abs(residual))), float(np.sqrt(np.mean(residual**2)))

    model_mae, model_rmse = metrics(predictions)
    seasonal_mae, seasonal_rmse = metrics(seasonal)
    return PatchTSTBaselineResult(
        model_mae_kw=model_mae,
        model_rmse_kw=model_rmse,
        seasonal_persistence_mae_kw=seasonal_mae,
        seasonal_persistence_rmse_kw=seasonal_rmse,
        selected_epoch=best_epoch,
        train_windows=len(train_x),
        validation_windows=len(validation_x),
        test_windows=len(test_x),
        train_mean_kw=mean,
        train_scale_kw=scale,
    )
