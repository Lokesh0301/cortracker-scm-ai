"""
Inventory Management API Routes
─────────────────────────────────
GET  /api/v1/inventory                — Current inventory levels
POST /api/v1/inventory/reorder-alert  — Trigger AI reorder recommendation
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field

from src.api.middleware.auth import verify_api_key

logger = structlog.get_logger(__name__)
router = APIRouter()


class ReorderRecommendation(BaseModel):
    sku_id: str
    current_stock: int
    reorder_point: int
    recommended_order_qty: int
    urgency: str  # low | medium | high | critical
    ai_reasoning: str


@router.get(
    "/inventory",
    summary="Get current inventory levels with AI-enriched insights",
)
async def get_inventory(
    _: Annotated[None, Depends(verify_api_key)],
    warehouse_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict:
    """
    Returns current inventory snapshot with AI-calculated reorder flags.
    TODO: Replace with real inventory DB query.
    """
    import random
    random.seed(7)
    items = [
        {
            "sku_id": f"SKU-{str(i).zfill(3)}",
            "current_stock": random.randint(0, 2000),
            "reorder_point": 200,
            "days_of_supply": random.randint(0, 90),
            "status": random.choice(["in_stock", "low_stock", "out_of_stock"]),
        }
        for i in range(1, 101)
    ]
    start = (page - 1) * page_size
    return {
        "warehouse_id": warehouse_id or "ALL",
        "total": len(items),
        "page": page,
        "items": items[start : start + page_size],
    }


@router.post(
    "/inventory/reorder-alert",
    response_model=ReorderRecommendation,
    status_code=status.HTTP_200_OK,
    summary="AI-powered reorder quantity recommendation",
)
async def get_reorder_recommendation(
    sku_id: str,
    _: Annotated[None, Depends(verify_api_key)],
) -> ReorderRecommendation:
    """
    Combines demand forecast + current stock to recommend an optimal reorder quantity.
    TODO: Integrate DemandForecastAgent output for real recommendations.
    """
    return ReorderRecommendation(
        sku_id=sku_id.upper(),
        current_stock=150,
        reorder_point=200,
        recommended_order_qty=850,
        urgency="high",
        ai_reasoning=(
            f"Current stock of 150 units is below the reorder point of 200. "
            f"Based on a 30-day demand forecast of ~500 units/week and a 14-day supplier "
            f"lead time, ordering 850 units now will maintain a 2-week safety buffer."
        ),
    )
