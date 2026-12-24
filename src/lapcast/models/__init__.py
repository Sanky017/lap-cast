"""Forecasting models. Import deep models from lapcast.models.deep explicitly."""

from lapcast.models.baselines import (
    MovingAverageModel,
    PersistenceModel,
    StintLinearModel,
)
from lapcast.models.classical import HistGradientBoostingModel, RidgeModel

__all__ = [
    "PersistenceModel",
    "MovingAverageModel",
    "StintLinearModel",
    "RidgeModel",
    "HistGradientBoostingModel",
]
