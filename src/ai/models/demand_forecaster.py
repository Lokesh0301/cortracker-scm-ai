"""
Demand Forecaster — ML Model Wrapper
─────────────────────────────────────
Wraps an XGBoost + statsmodels SARIMAX ensemble for SKU-level demand forecasting.
Model artifacts are loaded from S3 / local path at startup.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from functools import cached_property
from pathlib import Path
from typing import Any

import numpy as np
import structlog

from src.core.config import settings

logger = structlog.get_logger(__name__)


class DemandForecaster:
    """
    Hybrid demand forecasting model.

    Architecture:
      - SARIMAX: captures trend, seasonality, and ARIMA components
      - XGBoost: captures non-linear feature interactions (promotions, weather, lag features)
      - Ensemble: weighted average (60% XGB, 40% SARIMAX) tuned on validation set
    """

    MODEL_VERSION = "v1.2.0"
    ENSEMBLE_WEIGHTS = {"xgb": 0.6, "sarimax": 0.4}

    def __init__(self) -> None:
        self._xgb_model: Any = None
        self._sarimax_model: Any = None
        self._loaded = False

    async def load(self) -> None:
        """Load model artifacts from disk/S3. Called once at startup."""
        if self._loaded:
            return

        logger.info("Loading demand forecast models", version=self.MODEL_VERSION)

        # Run blocking I/O in executor to avoid blocking the event loop
        await asyncio.get_event_loop().run_in_executor(None, self._load_models_sync)
        self._loaded = True
        logger.info("Demand forecast models loaded")

    def _load_models_sync(self) -> None:
        """Synchronous model loading (runs in thread pool)."""
        # TODO: load real artifacts from S3 or local path
        # artifact_path = Path(settings.model_artifacts_path)
        # self._xgb_model = xgb.XGBRegressor()
        # self._xgb_model.load_model(artifact_path / "demand_xgb_v1.2.0.json")
        # with open(artifact_path / "demand_sarimax_v1.2.0.pkl", "rb") as f:
        #     self._sarimax_model = pickle.load(f)
        pass  # Placeholder — remove when real artifacts are available

    async def predict(
        self,
        historical_data: list[dict[str, Any]],
        horizon_days: int,
        confidence_interval: float = 0.95,
    ) -> list[dict[str, Any]]:
        """
        Generate demand forecast for the next `horizon_days`.

        Returns:
            List of dicts with keys: date, predicted_demand, lower_ci, upper_ci, historical_avg
        """
        await self.load()

        demands = [float(d.get("demand", 0)) for d in historical_data]
        historical_avg = float(np.mean(demands)) if demands else 500.0
        historical_std = float(np.std(demands)) if demands else 50.0

        # Run CPU-bound forecasting in thread pool
        forecast = await asyncio.get_event_loop().run_in_executor(
            None,
            self._forecast_sync,
            demands,
            horizon_days,
            confidence_interval,
            historical_avg,
            historical_std,
        )

        # Attach metadata
        today = date.today()
        result = []
        for i, point in enumerate(forecast):
            result.append({
                "date": str(today + timedelta(days=i + 1)),
                "predicted_demand": round(point["mean"], 1),
                "lower_ci": round(point["lower"], 1),
                "upper_ci": round(point["upper"], 1),
                "historical_avg": round(historical_avg, 1),
            })

        logger.info(
            "Forecast generated",
            horizon_days=horizon_days,
            avg_forecast=round(float(np.mean([r["predicted_demand"] for r in result])), 1),
        )
        return result

    def _forecast_sync(
        self,
        demands: list[float],
        horizon_days: int,
        ci: float,
        historical_avg: float,
        historical_std: float,
    ) -> list[dict[str, float]]:
        """
        Placeholder forecasting logic.
        Replace with real SARIMAX + XGBoost inference.
        """
        import random
        random.seed(42)

        z = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}.get(ci, 1.96)
        results = []

        # Simulate a trend + noise forecast
        trend_slope = 0.5  # slight upward trend
        for i in range(horizon_days):
            mean = historical_avg + trend_slope * i + random.gauss(0, historical_std * 0.3)
            margin = z * historical_std * (1 + 0.01 * i)  # widening CI over time
            results.append({
                "mean": max(0.0, mean),
                "lower": max(0.0, mean - margin),
                "upper": mean + margin,
            })

        return results

    @property
    def is_loaded(self) -> bool:
        return self._loaded
