"""
Unit tests for DemandForecastAgent
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date, timedelta

from src.ai.agents.demand_forecast_agent import (
    DemandForecastAgent,
    DemandForecastInput,
    DemandForecastState,
)
from src.core.exceptions import InsufficientDataError


@pytest.fixture
def agent():
    with patch("src.ai.agents.demand_forecast_agent.ChatOpenAI"), \
         patch("src.ai.agents.demand_forecast_agent.DemandForecaster"):
        return DemandForecastAgent()


@pytest.fixture
def base_state() -> DemandForecastState:
    today = date.today()
    return {
        "sku_id": "SKU-001",
        "horizon_days": 7,
        "historical_data": [
            {"date": str(today - timedelta(days=90 - i)), "demand": 500 + i}
            for i in range(90)
        ],
        "external_signals": {},
        "ml_forecast": [],
        "anomalies": [],
        "llm_analysis": "",
        "confidence_score": 0.0,
        "alerts": [],
        "error": None,
    }


class TestDemandForecastAgentNodes:

    @pytest.mark.asyncio
    async def test_fetch_data_returns_historical_data(self, agent, base_state):
        """fetch_data node should populate historical_data and external_signals."""
        empty_state = {**base_state, "historical_data": []}
        result = await agent._fetch_data(empty_state)

        assert len(result["historical_data"]) > 0
        assert "weather_risk" in result["external_signals"]
        assert "upcoming_promotions" in result["external_signals"]

    @pytest.mark.asyncio
    async def test_run_ml_forecast_raises_on_insufficient_data(self, agent, base_state):
        """Should raise InsufficientDataError when < 30 days of history."""
        state = {**base_state, "historical_data": [{"date": "2025-01-01", "demand": 100}]}

        with pytest.raises(InsufficientDataError):
            await agent._run_ml_forecast(state)

    @pytest.mark.asyncio
    async def test_detect_anomalies_no_anomalies_on_clean_forecast(self, agent, base_state):
        """Should return no anomalies when CI is narrow and demand is stable."""
        state = {
            **base_state,
            "ml_forecast": [
                {
                    "date": "2025-07-01",
                    "predicted_demand": 500.0,
                    "lower_ci": 470.0,
                    "upper_ci": 530.0,
                    "historical_avg": 500.0,
                }
            ],
        }
        result = await agent._detect_anomalies(state)
        assert result["anomalies"] == []
        assert result["alerts"] == []

    @pytest.mark.asyncio
    async def test_detect_anomalies_flags_high_uncertainty(self, agent, base_state):
        """Wide CI (>50% of demand) should trigger an alert."""
        state = {
            **base_state,
            "ml_forecast": [
                {
                    "date": "2025-07-01",
                    "predicted_demand": 100.0,
                    "lower_ci": 0.0,
                    "upper_ci": 200.0,   # 200% CI width
                    "historical_avg": 100.0,
                }
            ],
        }
        result = await agent._detect_anomalies(state)
        assert len(result["anomalies"]) == 1
        assert result["anomalies"][0]["reason"] == "high_uncertainty"
        assert len(result["alerts"]) >= 1

    @pytest.mark.asyncio
    async def test_generate_narrative_calls_llm(self, agent, base_state):
        """Narrative generation should invoke the LLM and return non-empty string."""
        mock_response = MagicMock()
        mock_response.content = "Demand is expected to remain stable over the next 7 days."
        agent.llm.ainvoke = AsyncMock(return_value=mock_response)

        state = {
            **base_state,
            "ml_forecast": [
                {
                    "date": "2025-07-01",
                    "predicted_demand": 500.0,
                    "lower_ci": 450.0,
                    "upper_ci": 550.0,
                    "historical_avg": 500.0,
                }
            ],
            "anomalies": [],
            "external_signals": {"weather_risk": "low", "upcoming_promotions": [], "macro_trend": "stable"},
        }

        result = await agent._generate_narrative(state)
        assert result["llm_analysis"] != ""
        assert 0.0 <= result["confidence_score"] <= 1.0
        agent.llm.ainvoke.assert_called_once()


class TestDemandForecastInput:

    def test_sku_id_is_stripped_and_uppercased(self):
        """SKU IDs should be normalized."""
        from src.api.routes.demand_forecast import DemandForecastRequest
        req = DemandForecastRequest(sku_id="  sku-001  ", horizon_days=7)
        assert req.sku_id == "SKU-001"

    def test_horizon_days_bounds(self):
        """horizon_days must be between 1 and 90."""
        from pydantic import ValidationError
        from src.api.routes.demand_forecast import DemandForecastRequest

        with pytest.raises(ValidationError):
            DemandForecastRequest(sku_id="SKU-001", horizon_days=0)

        with pytest.raises(ValidationError):
            DemandForecastRequest(sku_id="SKU-001", horizon_days=91)
