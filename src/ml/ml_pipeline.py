"""
ML Pipeline
===========

Provides two machine-learning models for the AeroNet simulation:

1. **Anomaly Classifier** — detects flight anomalies from drone telemetry
   (battery drop, speed, route deviation) using a Random Forest Classifier.
   The model is trained on synthetic data; rule-based labelling makes the
   decision boundary transparent and easy to defend.

2. **Demand Forecaster** — predicts expected delivery volume from time-of-day
   and weather features using a Random Forest Regressor.  The model is trained
   on the Bike Sharing Demand dataset when available, and falls back to a
   hard-coded heuristic when the dataset is absent.

Design improvements over the original
--------------------------------------
- **No import side effects**: models are trained lazily on first use via
  :func:`get_pipeline`, not at module import time.
- **No ``print()`` in production code**: all output goes through ``logging``.
- **Comparison models** (KNN, Naive Bayes, Linear Regression) are trained once
  for academic reporting and their metrics stored — not re-printed on every
  call.
- **Graceful degradation**: the demand model falls back to a heuristic when the
  training CSV is absent, so the application works in any environment.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "raw"
_BIKE_SHARING_CSV = _DATA_DIR / "train.csv"

_ANOMALY_LABELS: List[str] = ["Normal", "Battery Anomaly", "Route Anomaly", "Sensor Spike"]

# Synthetic anomaly thresholds (tunable via config in future iterations)
_BATTERY_ANOMALY_THRESHOLD = 0.8
_ROUTE_ANOMALY_THRESHOLD = 0.8
_SENSOR_SPIKE_THRESHOLD = 0.9

# Peak hours for the demand heuristic fallback
_PEAK_HOURS = frozenset({8, 9, 12, 13, 17, 18, 19})
_PEAK_DEMAND = 150
_BASE_DEMAND = 50

# Random seed for reproducibility
_RANDOM_SEED = 42
_N_SYNTHETIC_SAMPLES = 1_000
_TEST_SIZE = 0.2


# ---------------------------------------------------------------------------
# ML Pipeline class
# ---------------------------------------------------------------------------


class AeroNetML:
    """
    Encapsulates the anomaly classification and demand forecasting models.

    Models are trained lazily via :meth:`ensure_trained` / :meth:`train_all`.
    Accessing :attr:`is_trained` tells callers whether training has occurred.

    Attributes:
        anomaly_model:         Trained RandomForestClassifier for anomaly detection.
        demand_model:          Trained model for delivery demand regression.
        anomaly_metrics:       Accuracy scores for RF, KNN, and Naive Bayes.
        demand_metrics:        MAE and RMSE for Linear Regression and RF Regressor.
        is_demand_model_real:  ``True`` when trained on the Bike Sharing CSV.
    """

    def __init__(self) -> None:
        self.anomaly_model: Optional[RandomForestClassifier] = None
        self.demand_model: Optional[RandomForestRegressor] = None
        self.anomaly_metrics: Dict[str, float] = {}
        self.demand_metrics: Dict[str, float] = {}
        self.is_demand_model_real: bool = False
        self._trained: bool = False

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def _train_anomaly_model(self) -> None:
        """
        Build and train the anomaly classifier on synthetic telemetry data.

        Three-feature telemetry vectors ``[battery_drop, speed, route_deviation]``
        are labelled using deterministic threshold rules so the boundary is
        interpretable without real flight data.
        """
        np.random.seed(_RANDOM_SEED)
        X = np.random.rand(_N_SYNTHETIC_SAMPLES, 3)
        y = np.zeros(_N_SYNTHETIC_SAMPLES, dtype=int)

        for i in range(_N_SYNTHETIC_SAMPLES):
            if X[i, 0] > _BATTERY_ANOMALY_THRESHOLD:
                y[i] = 1   # Battery Anomaly
            elif X[i, 2] > _ROUTE_ANOMALY_THRESHOLD:
                y[i] = 2   # Route Anomaly
            elif X[i, 1] > _SENSOR_SPIKE_THRESHOLD:
                y[i] = 3   # Sensor Spike

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=_TEST_SIZE, random_state=_RANDOM_SEED
        )

        # Primary model: Random Forest
        rf = RandomForestClassifier(n_estimators=100, random_state=_RANDOM_SEED)
        rf.fit(X_train, y_train)
        rf_pred = rf.predict(X_test)

        # Comparison models (for academic reporting)
        knn = KNeighborsClassifier(n_neighbors=5)
        knn.fit(X_train, y_train)

        nb = GaussianNB()
        nb.fit(X_train, y_train)

        self.anomaly_model = rf
        self.anomaly_metrics = {
            "random_forest_accuracy": float(accuracy_score(y_test, rf_pred)),
            "knn_accuracy": float(accuracy_score(y_test, knn.predict(X_test))),
            "naive_bayes_accuracy": float(accuracy_score(y_test, nb.predict(X_test))),
            "confusion_matrix": confusion_matrix(y_test, rf_pred).tolist(),
        }

        logger.info(
            "Anomaly classifier trained — RF acc=%.4f  KNN=%.4f  NB=%.4f",
            self.anomaly_metrics["random_forest_accuracy"],
            self.anomaly_metrics["knn_accuracy"],
            self.anomaly_metrics["naive_bayes_accuracy"],
        )

    def _train_demand_model(self) -> None:
        """
        Train the demand forecasting model.

        Uses the Kaggle Bike Sharing Demand dataset when available at
        ``data/raw/train.csv``.  Falls back to a peak-hour heuristic
        when the file is absent.
        """
        if not _BIKE_SHARING_CSV.exists():
            logger.warning(
                "Bike Sharing dataset not found at %s — demand model will use heuristic fallback.",
                _BIKE_SHARING_CSV,
            )
            self.is_demand_model_real = False
            return

        try:
            df = pd.read_csv(_BIKE_SHARING_CSV)
            df["datetime"] = pd.to_datetime(df["datetime"])
            df["hour"] = df["datetime"].dt.hour

            features = ["hour", "temp", "humidity"]
            X = df[features]
            y = df["count"]

            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=_TEST_SIZE, random_state=_RANDOM_SEED
            )

            # Comparison: Linear Regression
            lr = LinearRegression()
            lr.fit(X_train, y_train)
            lr_pred = lr.predict(X_test)

            # Primary: Random Forest Regressor
            rf = RandomForestRegressor(n_estimators=100, random_state=_RANDOM_SEED)
            rf.fit(X_train, y_train)
            rf_pred_val = rf.predict(X_test)

            self.demand_model = rf
            self.is_demand_model_real = True
            self.demand_metrics = {
                "lr_mae": float(mean_absolute_error(y_test, lr_pred)),
                "lr_rmse": float(np.sqrt(mean_squared_error(y_test, lr_pred))),
                "rf_mae": float(mean_absolute_error(y_test, rf_pred_val)),
                "rf_rmse": float(np.sqrt(mean_squared_error(y_test, rf_pred_val))),
            }

            logger.info(
                "Demand model trained on real data — RF MAE=%.2f RMSE=%.2f | LR MAE=%.2f RMSE=%.2f",
                self.demand_metrics["rf_mae"],
                self.demand_metrics["rf_rmse"],
                self.demand_metrics["lr_mae"],
                self.demand_metrics["lr_rmse"],
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to train demand model from CSV: %s", exc, exc_info=True)
            self.is_demand_model_real = False

    def train_all(self) -> None:
        """Train both models. Idempotent — no-op if already trained."""
        if self._trained:
            return
        logger.info("Training AeroNet ML pipeline …")
        self._train_anomaly_model()
        self._train_demand_model()
        self._trained = True
        logger.info("ML pipeline ready.")

    def ensure_trained(self) -> None:
        """Lazily train models on first use."""
        if not self._trained:
            self.train_all()

    # ------------------------------------------------------------------
    # Inference
    # ------------------------------------------------------------------

    def detect_anomaly(
        self,
        battery_drop: float,
        speed: float,
        route_deviation: float,
    ) -> str:
        """
        Classify drone telemetry and return an anomaly label.

        Args:
            battery_drop:    Normalised battery drop rate (0–1).
            speed:           Current drone speed (0–1 scale).
            route_deviation: Deviation from the planned route (0–1 scale).

        Returns:
            One of ``"Normal"``, ``"Battery Anomaly"``, ``"Route Anomaly"``,
            or ``"Sensor Spike"``.
        """
        self.ensure_trained()
        assert self.anomaly_model is not None
        features = np.array([[battery_drop, speed, route_deviation]])
        pred_idx = int(self.anomaly_model.predict(features)[0])
        label = _ANOMALY_LABELS[pred_idx]
        logger.debug(
            "Anomaly detection: battery=%.2f speed=%.2f deviation=%.2f → %s",
            battery_drop, speed, route_deviation, label,
        )
        return label

    def predict_demand(
        self,
        hour: int,
        temp: float,
        humidity: float,
    ) -> int:
        """
        Predict the expected delivery demand for given conditions.

        Args:
            hour:     Hour of day (0–23).
            temp:     Temperature in °C.
            humidity: Relative humidity (0–100).

        Returns:
            Predicted demand count (non-negative integer).
        """
        self.ensure_trained()

        if self.demand_model is not None and self.is_demand_model_real:
            features = pd.DataFrame(
                {"hour": [hour], "temp": [temp], "humidity": [humidity]}
            )
            try:
                value = int(max(0, self.demand_model.predict(features)[0]))
                logger.debug("Demand prediction: hour=%d → %d", hour, value)
                return value
            except Exception as exc:  # noqa: BLE001
                logger.warning("Demand model prediction failed: %s — using heuristic.", exc)

        # Heuristic fallback
        value = _PEAK_DEMAND if hour in _PEAK_HOURS else _BASE_DEMAND
        logger.debug("Demand heuristic fallback: hour=%d → %d", hour, value)
        return value


# ---------------------------------------------------------------------------
# Lazy singleton
# ---------------------------------------------------------------------------

_pipeline: Optional[AeroNetML] = None


def get_pipeline() -> AeroNetML:
    """
    Return the shared :class:`AeroNetML` singleton, training it on first call.

    This pattern prevents training at import time, which would cause
    side effects (print output, CPU usage) simply from importing the module.

    Returns:
        The trained :class:`AeroNetML` instance.
    """
    global _pipeline
    if _pipeline is None:
        _pipeline = AeroNetML()
        _pipeline.train_all()
    return _pipeline


# ---------------------------------------------------------------------------
# Backward-compat shim
# ---------------------------------------------------------------------------

class _PipelineProxy:
    """
    Lazy proxy so that ``from src.ml.ml_pipeline import pipeline`` still works.

    Access to any attribute triggers lazy initialisation.
    """

    def __getattr__(self, name: str):
        return getattr(get_pipeline(), name)


pipeline = _PipelineProxy()
