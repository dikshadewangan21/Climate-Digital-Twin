"""
Multi-Horizon GRU and Chronological ClimateLSTM Benchmark Wrappers.

Note: Preserves `ai/model.py::ClimateLSTM` completely untouched while providing
a multi-horizon (1, 3, 5, 7-day) direct-forecasting GRU and LSTM wrapper for
fair, leakage-free comparison on the multi-source dataset.
"""

from __future__ import annotations

import torch
import torch.nn as nn


class MultiHorizonGRU(nn.Module):
    """2-layer GRU encoder with LayerNorm and direct multi-horizon projection."""

    def __init__(
        self,
        input_size: int = 16,
        hidden_size: int = 96,
        num_layers: int = 2,
        num_horizons: int = 4,
        output_size: int = 7,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.num_horizons = num_horizons
        self.output_size = output_size
        self.gru = nn.GRU(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.norm = nn.LayerNorm(hidden_size)
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Sequential(
            nn.Linear(hidden_size, hidden_size),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size, num_horizons * output_size),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (B, T, F) -> (B, H, D)
        out, _ = self.gru(x)
        h = self.norm(out[:, -1, :])
        y = self.head(self.dropout(h))
        return y.view(-1, self.num_horizons, self.output_size)


class MultiHorizonLSTM(nn.Module):
    """
    Multi-horizon benchmark counterpart of the existing ClimateLSTM architecture
    (2-layer LSTM + LayerNorm + Dropout) evaluated under identical chronological splits.
    """

    def __init__(
        self,
        input_size: int = 16,
        hidden_size: int = 96,
        num_layers: int = 2,
        num_horizons: int = 4,
        output_size: int = 7,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.num_horizons = num_horizons
        self.output_size = output_size
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.norm = nn.LayerNorm(hidden_size)
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(hidden_size, num_horizons * output_size)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        h = self.norm(out[:, -1, :])
        y = self.head(self.dropout(h))
        return y.view(-1, self.num_horizons, self.output_size)
