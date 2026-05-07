"""
Demand Forecast API Routes
──────────────────────────
POST /api/v1/demand/forecast        — Run demand forecast for a SKU
GET  /api/v1/demand/forecast/{id}  — Retrieve a saved forecast by ID
GET  /api/v1/demand/skus           — List available SKUs
"""

from __future__ import annotations

import uuid
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator

from src.ai.agents.demand_forecast_agent import (
    DemandForecastAgent,
    DemandForecastInput,
    DemandForecastOutput,
)
from src.api.middleware.auth import verify_api_key
from src.core.config import settings
from src.core.exceptions import AgentError, InsufficientDataError

logger = structlog.get_logger(__name__)
router = APIRouter()

# Dependency injection for the agent (singleton pattern)
_agent: DemandForecastAgent | None = None


def get_demand_agent() -> DemandForecastAgent:
    global _agent
    if _agent is None:
        _agent = DemandForecastAgent()
    return _agent


# ── Request / Response schemas ────────────────────────────────────────────────

class DemandForecastRequest(BaseModel):
    sku_id: str = Field(..., min_length=1, max_length=100, examples=["SKU-001"])
    horizon_days: int = Field(
        default=30,
        ge=1,
        le=90,
        description="Forecast horizon in days (1–90)",
    )
    include_external_signals: bool = Field(
        default=True,
        description="Include weather, promotions, and macro signals",
    )

    @field_validator("sku_id")
    @classmethod
    def sanitize_sku_id(cls, v: str) -> str:
        return v.strip().upper()


class ForecastPoint(BaseModel):
    date: str
    predicted_demand: float
    lower_ci: float
    upper_ci: float
    historical_avg: float


class DemandForecastResponse(BaseModel):
    request_id: str = Field(description="Unique identifier for this forecast request")
    sku_id: str
    horizon_days: int
    forecast: list[ForecastPoint]
    narrative: str = Field(description="LLM-generated forecast narrative")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Overall forecast confidence")
    alerts: list[str] = Field(default_factory=list)
    model_version: str = "demand_forecaster_v1.2.0"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/demand/forecast",
    response_model=DemandForecastResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate AI demand forecast for a SKU",
    responses={
        400: {"description": "Insufficient historical data"},
        422: {"description": "Validation error"},
        500: {"description": "Forecasting agent error"},
    },
)
async def create_demand_forecast(
    request: DemandForecastRequest,
    agent: Annotated[DemandForecastAgent, Depends(get_demand_agent)],
    _: Annotated[None, Depends(verify_api_key)],
) -> DemandForecastResponse:
    """
    Run the AI demand forecasting pipeline for a given SKU.

    This endpoint:
    1. Fetches historical sales data from the data lake
    2. Runs the XGBoost + SARIMAX ensemble ML model
    3. Detects anomalies (demand spikes, high uncertainty)
    4. Generates a GPT-4o narrative with procurement recommendations
    """
    request_id = str(uuid.uuid4())
    log = logger.bind(request_id=request_id, sku_id=request.sku_id)
    log.info("Demand forecast request received", horizon_days=request.horizon_days)

    try:
        output: DemandForecastOutput = await agent.run(
            DemandForecastInput(
                sku_id=request.sku_id,
                horizon_days=request.horizon_days,
                include_external_signals=request.include_external_signals,
            )
        )
    except InsufficientDataError as exc:
        log.warning("Insufficient data for forecast", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except AgentError as exc:
        log.error("Forecast agent error", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Forecast generation failed. Please retry.",
        ) from exc

    log.info(
        "Demand forecast complete",
        confidence_score=round(output.confidence_score, 3),
        alerts=len(output.alerts),
    )

    return DemandForecastResponse(
        request_id=request_id,
        sku_id=output.sku_id,
        horizon_days=output.horizon_days,
        forecast=[ForecastPoint(**p) for p in output.forecast],
        narrative=output.narrative,
        confidence_score=output.confidence_score,
        alerts=output.alerts,
    )


@router.get(
    "/demand/skus",
    summary="List available SKUs for forecasting",
    response_model=list[dict],
)
async def list_skus(
    _: Annotated[None, Depends(verify_api_key)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> list[dict]:
    """
    Returns paginated list of SKUs with their data availability status.
    TODO: Replace with real DB query.
    """
    mock_skus = [
        {"sku_id": f"SKU-{str(i).zfill(3)}", "data_available": True, "history_days": 90}
        for i in range(1, 101)
    ]
    start = (page - 1) * page_size
    return mock_skus[start : start + page_size]
