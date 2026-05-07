"""
Supplier Risk Scorer — Gradient Boosting Model Wrapper
───────────────────────────────────────────────────────
Predicts a 0-1 risk score from structured supplier features.
Trained offline on historical supplier performance data.
"""

from __future__ import annotations

import asyncio
from typing import Any

import numpy as np
import structlog

logger = structlog.get_logger(__name__)

# Feature order must match training pipeline
FEATURE_COLUMNS = [
    "on_time_delivery_rate",
    "defect_rate_pct",
    "avg_lead_time_days",
    "lead_time_variance_days",
    "years_in_business",
    "financial_stability_score",
    "dependency_concentration",
    "open_disputes",
    "contract_compliance_score",
]

GEOGRAPHIC_RISK_MAP = {"low": 0.1, "medium": 0.4, "high": 0.7, "critical": 1.0}


class SupplierScorer:
    """
    XGBoost gradient boosting classifier for supplier risk.

    Input: structured supplier profile dict
    Output: float in [0, 1] where 1 = maximum risk
    """

    MODEL_VERSION = "v2.0.1"

    def __init__(self) -> None:
        self._model: Any = None
        self._loaded = False

    async def load(self) -> None:
        if self._loaded:
            return
        logger.info("Loading supplier risk model", version=self.MODEL_VERSION)
        await asyncio.get_event_loop().run_in_executor(None, self._load_sync)
        self._loaded = True

    def _load_sync(self) -> None:
        # TODO: load real XGBoost model artifact
        # import xgboost as xgb
        # self._model = xgb.XGBClassifier()
        # self._model.load_model("artifacts/models/supplier_risk_xgb_v2.0.1.json")
        pass

    async def score(self, supplier_profile: dict[str, Any]) -> float:
        """Return a risk score 0-1 for the given supplier profile."""
        await self.load()

        features = self._extract_features(supplier_profile)

        score = await asyncio.get_event_loop().run_in_executor(
            None, self._predict_sync, features
        )

        logger.debug("Supplier scored", score=round(score, 3))
        return float(np.clip(score, 0.0, 1.0))

    def _extract_features(self, profile: dict[str, Any]) -> list[float]:
        geo_risk_numeric = GEOGRAPHIC_RISK_MAP.get(
            profile.get("geographic_risk", "low"), 0.4
        )
        return [
            float(profile.get("on_time_delivery_rate", 0.9)),
            float(profile.get("defect_rate_pct", 1.0)),
            float(profile.get("avg_lead_time_days", 14)),
            float(profile.get("lead_time_variance_days", 3)),
            float(profile.get("years_in_business", 5)),
            float(profile.get("financial_stability_score", 0.7)),
            float(profile.get("dependency_concentration", 0.3)),
            float(profile.get("open_disputes", 0)),
            float(profile.get("contract_compliance_score", 0.9)),
            geo_risk_numeric,
        ]

    def _predict_sync(self, features: list[float]) -> float:
        """
        Placeholder heuristic scoring until real model artifact is available.
        Replace with: return float(self._model.predict_proba([features])[0][1])
        """
        otd = features[0]          # on_time_delivery_rate
        defect = features[1]       # defect_rate_pct
        fin_stability = features[5]
        concentration = features[6]
        open_disputes = features[7]

        # Simple weighted heuristic
        risk = (
            0.30 * (1.0 - otd) +                        # low OTD = more risk
            0.20 * min(defect / 10.0, 1.0) +            # defect rate
            0.20 * (1.0 - fin_stability) +               # financial instability
            0.15 * concentration +                       # concentration risk
            0.15 * min(open_disputes / 5.0, 1.0)        # open disputes
        )
        return float(risk)
