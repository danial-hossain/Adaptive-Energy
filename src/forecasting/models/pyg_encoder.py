"""Optional PyTorch Geometric encoder with the graph encoder output contract."""

from __future__ import annotations

import torch
from torch import nn


class PyGEncoderError(ValueError):
    """Invalid PyG encoder input or unavailable optional dependency."""


class PyGGraphEncoder(nn.Module):
    """Apply GCNConv independently to each batch/time graph slice."""

    def __init__(self, input_dim: int, hidden_dim: int = 64, num_layers: int = 2):
        super().__init__()
        if input_dim < 1 or hidden_dim < 1 or num_layers < 1:
            raise PyGEncoderError("input_dim, hidden_dim, and num_layers must be positive.")
        try:
            from torch_geometric.nn import GCNConv
        except ImportError as exc:
            raise ImportError(
                "The PyG encoder is optional; install requirements-pyg.txt."
            ) from exc
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        dims = [input_dim] + [hidden_dim] * num_layers
        self.layers = nn.ModuleList(
            GCNConv(dims[index], dims[index + 1])
            for index in range(num_layers)
        )

    def forward(
        self,
        inputs: torch.Tensor,
        edge_index: torch.Tensor,
        edge_weight: torch.Tensor | None = None,
    ) -> torch.Tensor:
        if (
            not isinstance(inputs, torch.Tensor)
            or inputs.ndim != 4
            or inputs.dtype != torch.float32
            or not torch.isfinite(inputs).all()
            or any(size < 1 for size in inputs.shape)
        ):
            raise PyGEncoderError(
                "inputs must be finite float32 [batch, lookback, nodes, features]."
            )
        if inputs.shape[-1] != self.input_dim:
            raise PyGEncoderError(f"Expected {self.input_dim} input features.")
        if inputs.device != next(self.parameters()).device:
            raise PyGEncoderError("inputs and encoder parameters must be on the same device.")
        node_count = inputs.shape[2]
        if (
            not isinstance(edge_index, torch.Tensor)
            or edge_index.dtype != torch.int64
            or edge_index.ndim != 2
            or edge_index.shape[0] != 2
        ):
            raise PyGEncoderError("edge_index must be int64 with shape [2, edges].")
        edge_index = edge_index.to(inputs.device)
        if edge_index.numel() and (
            int(edge_index.min()) < 0 or int(edge_index.max()) >= node_count
        ):
            raise PyGEncoderError("edge_index contains a node outside the graph.")
        if edge_index.numel() and torch.any(edge_index[0] == edge_index[1]):
            raise PyGEncoderError("Explicit self-loops are not supported.")
        if edge_index.shape[1]:
            keys = edge_index[0] * node_count + edge_index[1]
            if torch.unique(keys).numel() != keys.numel():
                raise PyGEncoderError("Duplicate directed edges are not supported.")
        if edge_weight is not None and (
            not isinstance(edge_weight, torch.Tensor)
            or edge_weight.ndim != 1
            or edge_weight.shape[0] != edge_index.shape[1]
            or not edge_weight.is_floating_point()
            or not torch.isfinite(edge_weight).all()
            or torch.any(edge_weight < 0)
        ):
            raise PyGEncoderError("edge_weight must be finite, nonnegative, and match edges.")

        graph_count = inputs.shape[0] * inputs.shape[1]
        flat = inputs.reshape(graph_count * node_count, self.input_dim)
        if edge_index.shape[1]:
            offsets = torch.arange(graph_count, device=inputs.device) * node_count
            batched_edges = (edge_index.unsqueeze(0) + offsets[:, None, None])
            batched_edges = batched_edges.permute(1, 0, 2).reshape(2, -1)
            batched_weights = (
                None
                if edge_weight is None
                else edge_weight.to(device=inputs.device).repeat(graph_count)
            )
        else:
            batched_edges = edge_index.new_empty((2, 0))
            batched_weights = None
        for layer in self.layers:
            flat = torch.relu(layer(flat, batched_edges, batched_weights))
        return flat.reshape(*inputs.shape[:3], self.hidden_dim)
