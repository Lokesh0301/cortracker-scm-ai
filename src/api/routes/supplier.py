"""
Supplier Risk API Routes
─────────────────────────
POST /api/v1/suppliers/{id}/risk-score   — Score a supplier's risk
GET  /api/v1/suppliers                   — List suppliers with risk tiers
GET  /api/v1/suppliers/{id}              — Get supplier details
"""

from __future__ import annotations

import uuid
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, Field

from src.ai.agents.supplier_risk_agent import (
    RiskTier,
    SupplierRiskAgent,
    SupplierRiskInput,
    SupplierRiskOutput,
)
from src.api.middleware.auth import verify_api_key
from src.core.exceptions import AgentError

logger = structlog.get_logger(__name__)
router = APIRouter()

_agent: SupplierRiskAgent | None = None


def get_supplier_agent() -> SupplierRiskAgent:
    global _agent
    if _agent is None:
        _agent = SupplierRiskAgent()
    return _agent


# ── Schemas ───────────────────────────────────────────────────────────────────

class SupplierRiskResponse(BaseModel):
    request_id: str
    supplier_id: str
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_tier: RiskTier
    risk_factors: list[str]
    recommendations: list[str]
    compliance_flags: list[str]
    llm_assessment: str
    should_alert: bool
    alert_message: str | None = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/suppliers/{supplier_id}/risk-score",
    response_model=SupplierRiskResponse,
    status_code=status.HTTP_200_OK,
    summary="AI-powered supplier risk assessment",
)
async def score_supplier_risk(
    supplier_id: Annotated[str, Path(description="Supplier ID to assess")],
    agent: Annotated[SupplierRiskAgent, Depends(get_supplier_agent)],
    _: Annotated[None, Depends(verify_api_key)],
    include_news: bool = Query(default=True, description="Include news/market signals"),
) -> SupplierRiskResponse:
    """
    Run the full supplier risk assessment pipeline:
    1. Load structured supplier profile + compliance data
    2. Score via XGBoost ML model
    3. Fetch recent news signals
    4. GPT-4o reasoning layer for holistic risk assessment
    5. Blend scores (70% ML, 30% LLM) → final risk tier
    """
    request_id = str(uuid.uuid4())
    log = logger.bind(request_id=request_id, supplier_id=supplier_id)
    log.info("Supplier risk assessment requested")

    try:
        output: SupplierRiskOutput = await agent.run(
            SupplierRiskInput(
                supplier_id=supplier_id,
                include_news_signals=include_news,
            )
        )
    except AgentError as exc:
        log.error("Supplier risk agent failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Risk assessment failed. Please retry.",
        ) from exc

    alert_message = None
    if output.should_alert:
        alert_message = (
            f"🚨 SUPPLIER ALERT: {supplier_id} has been flagged as {output.risk_tier.upper()} risk "
            f"(score: {output.risk_score:.2f}). Immediate review recommended."
        )
        log.warning("Supplier risk alert triggered", risk_score=output.risk_score, tier=output.risk_tier)

    return SupplierRiskResponse(
        request_id=request_id,
        supplier_id=output.supplier_id,
        risk_score=output.risk_score,
        risk_tier=output.risk_tier,
        risk_factors=output.risk_factors,
        recommendations=output.recommendations,
        compliance_flags=output.compliance_flags,
        llm_assessment=output.llm_assessment,
        should_alert=output.should_alert,
        alert_message=alert_message,
    )


@router.get(
    "/suppliers",
    summary="List all suppliers with their current risk tiers",
)
async def list_suppliers(
    _: Annotated[None, Depends(verify_api_key)],
    risk_tier: RiskTier | None = Query(default=None, description="Filter by risk tier"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict:
    """
    Returns paginated supplier list. Filter by risk tier to surface high-risk suppliers.
    TODO: Replace with real DB query.
    """
    import random
    random.seed(99)
    suppliers = [
        {
            "supplier_id": f"SUP-{str(i).zfill(4)}",
            "name": f"Supplier {i}",
            "risk_tier": random.choice(list(RiskTier)),
            "last_scored_at": "2025-06-01T10:00:00Z",
        }
        for i in range(1, 201)
    ]
    if risk_tier:
        suppliers = [s for s in suppliers if s["risk_tier"] == risk_tier]

    start = (page - 1) * page_size
    return {
        "total": len(suppliers),
        "page": page,
        "page_size": page_size,
        "items": suppliers[start : start + page_size],
    }
