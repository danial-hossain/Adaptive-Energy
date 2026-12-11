import pytest
import torch

pytest.importorskip("torch_geometric")

from src.forecasting.models.pyg_encoder import PyGGraphEncoder


def test_pyg_encoder_preserves_shape_and_backpropagates():
    encoder = PyGGraphEncoder(input_dim=3, hidden_dim=5, num_layers=2)
    inputs = torch.randn(2, 4, 3, 3, requires_grad=True)
    edges = torch.tensor([[0, 1, 1, 2], [1, 0, 2, 1]], dtype=torch.int64)

    output = encoder(inputs, edges)
    assert output.shape == (2, 4, 3, 5)
    output.square().mean().backward()
    assert inputs.grad is not None
    assert torch.isfinite(inputs.grad).all()
    assert all(parameter.grad is not None for parameter in encoder.parameters())
