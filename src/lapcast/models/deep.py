"""CPU-friendly GRU/LSTM, TCN, and Transformer quantile forecasters (optional [dl])."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from lapcast.models.base import FeatureEncoder, ForecastModel


class _ForecastNet(nn.Module):
    def __init__(self, architecture: str, context_size: int, lag_count: int, horizon: int, hidden: int):
        super().__init__()
        self.architecture = architecture
        if architecture in {"gru", "lstm"}:
            recurrent = nn.GRU if architecture == "gru" else nn.LSTM
            self.sequence = recurrent(1, hidden, batch_first=True)
            seq_size = hidden
        elif architecture == "tcn":
            self.sequence = nn.Sequential(
                nn.Conv1d(1, hidden, kernel_size=3, padding=2, dilation=1), nn.ReLU(),
                nn.Conv1d(hidden, hidden, kernel_size=3, padding=4, dilation=2), nn.ReLU(),
                nn.AdaptiveAvgPool1d(1), nn.Flatten(),
            )
            seq_size = hidden
        elif architecture == "transformer":
            self.input_projection = nn.Linear(1, hidden)
            layer = nn.TransformerEncoderLayer(
                d_model=hidden, nhead=2, dim_feedforward=hidden * 2,
                batch_first=True, dropout=0.0, activation="gelu",
            )
            self.sequence = nn.TransformerEncoder(layer, num_layers=1)
            self.position = nn.Parameter(torch.zeros(1, lag_count, hidden))
            seq_size = hidden
        else:
            raise ValueError(f"Unknown deep architecture: {architecture}")
        self.head = nn.Sequential(
            nn.Linear(seq_size + context_size, hidden), nn.ReLU(),
            nn.Linear(hidden, horizon * 3),
        )
        self.horizon = horizon

    def forward(self, sequence: torch.Tensor, context: torch.Tensor) -> torch.Tensor:
        if self.architecture in {"gru", "lstm"}:
            _, state = self.sequence(sequence)
            encoded = state[0][-1] if isinstance(state, tuple) else state[-1]
        elif self.architecture == "tcn":
            encoded = self.sequence(sequence.transpose(1, 2))
        else:
            projected = self.input_projection(sequence) + self.position[:, : sequence.size(1)]
            encoded = self.sequence(projected).mean(dim=1)
        return self.head(torch.cat([encoded, context], dim=1)).view(-1, self.horizon, 3)


class DeepQuantileModel(ForecastModel):
    """Train a multi-horizon network with pinball loss for p10/p50/p90."""

    def __init__(
        self,
        architecture: str = "gru",
        horizon: int = 5,
        epochs: int = 35,
        batch_size: int = 128,
        hidden: int = 24,
        learning_rate: float = 0.002,
        seed: int = 42,
    ):
        super().__init__(horizon)
        self.name = architecture
        self.architecture = architecture
        self.epochs = epochs
        self.batch_size = batch_size
        self.hidden = hidden
        self.learning_rate = learning_rate
        self.seed = seed
        self.quantiles = torch.tensor([0.1, 0.5, 0.9], dtype=torch.float32)

    def _split(self, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        lag_indices = [
            index for index, column in enumerate(self.encoder.output_columns)
            if column.startswith("lap_time_lag_")
        ]
        lag_indices.sort(
            key=lambda index: int(self.encoder.output_columns[index].rsplit("_", 1)[-1]),
            reverse=True,
        )
        if not lag_indices:
            lag_indices = [0]
            matrix = np.column_stack([matrix, np.zeros(len(matrix), dtype=np.float32)])
        context_indices = [index for index in range(matrix.shape[1]) if index not in lag_indices]
        # lag_N ... lag_1 yields oldest-to-newest sequence.
        sequence = matrix[:, lag_indices].copy()[:, :, None]
        context = (
            matrix[:, context_indices]
            if context_indices
            else np.zeros((len(matrix), 1), dtype=np.float32)
        )
        self.lag_indices = lag_indices
        self.context_indices = context_indices
        return sequence.astype(np.float32), context.astype(np.float32)

    def fit(self, x: pd.DataFrame, y: np.ndarray) -> "DeepQuantileModel":
        started = time.perf_counter()
        torch.manual_seed(self.seed)
        np.random.seed(self.seed)
        target = self.target_matrix(y, self.horizon)
        self.encoder = FeatureEncoder().fit(x)
        raw = self.encoder.transform(x)
        self.means = raw.mean(axis=0)
        self.scales = raw.std(axis=0)
        self.scales[self.scales < 1e-6] = 1.0
        matrix = np.nan_to_num(
            (raw - self.means) / self.scales,
            nan=0.0,
            posinf=0.0,
            neginf=0.0,
        )
        sequence, context = self._split(matrix)
        torch.set_num_threads(1)
        self.network = _ForecastNet(
            self.architecture,
            context.shape[1],
            sequence.shape[1],
            self.horizon,
            self.hidden,
        )
        optimizer = torch.optim.AdamW(
            self.network.parameters(),
            lr=self.learning_rate,
            weight_decay=1e-4,
        )
        dataset = TensorDataset(
            torch.from_numpy(sequence),
            torch.from_numpy(context),
            torch.from_numpy(target),
        )
        loader = DataLoader(dataset, batch_size=self.batch_size, shuffle=True)
        taus = self.quantiles.view(1, 1, 3)
        self.network.train()
        for _ in range(self.epochs):
            for batch_sequence, batch_context, batch_target in loader:
                optimizer.zero_grad(set_to_none=True)
                prediction = self.network(batch_sequence, batch_context)
                error = batch_target.unsqueeze(-1) - prediction
                loss = torch.maximum(taus * error, (taus - 1.0) * error).mean()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.network.parameters(), 1.0)
                optimizer.step()
        self.network.eval()
        self.fit_seconds = time.perf_counter() - started
        self.size_bytes = sum(
            parameter.numel() * parameter.element_size()
            for parameter in self.network.parameters()
        )
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        started = time.perf_counter()
        raw = self.encoder.transform(x)
        matrix = np.nan_to_num(
            (raw - self.means) / self.scales,
            nan=0.0,
            posinf=0.0,
            neginf=0.0,
        )
        sequence, context = self._split(matrix)
        self.network.eval()
        with torch.inference_mode():
            output = self.network(
                torch.from_numpy(sequence),
                torch.from_numpy(context),
            ).cpu().numpy()
        self.predict_seconds += time.perf_counter() - started
        return np.sort(output, axis=-1)

    def state_dict(self) -> dict:
        return {
            "architecture": self.architecture,
            "horizon": self.horizon,
            "epochs": self.epochs,
            "batch_size": self.batch_size,
            "hidden": self.hidden,
            "learning_rate": self.learning_rate,
            "seed": self.seed,
        }
