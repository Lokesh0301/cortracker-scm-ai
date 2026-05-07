"""
Unit tests for SupplierRiskAgent
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.ai.agents.supplier_risk_agent import (
    RiskTier,
    SupplierRiskAgent,
    SupplierRiskInput,
    _score_to_tier,
)


@pytest.fixture
def agent():
    with patch("src.ai.agents.supplier_risk_agent.ChatOpenAI"), \
         patch("src.ai.agents.supplier_risk_agent.SupplierScorer"):
        return SupplierRiskAgent()


class TestScoreToTier:
    def test_low_risk(self):
        assert _score_to_tier(0.1) == RiskTier.LOW
        assert _score_to_tier(0.29) == RiskTier.LOW

    def test_medium_risk(self):
        assert _score_to_tier(0.3) == RiskTier.MEDIUM
        assert _score_to_tier(0.54) == RiskTier.MEDIUM

    def test_high_risk(self):
        assert _score_to_tier(0.55) == RiskTier.HIGH
        assert _score_to_tier(0.74) == RiskTier.HIGH

    def test_critical_risk(self):
        assert _score_to_tier(0.75) == RiskTier.CRITICAL
        assert _score_to_tier(1.0) == RiskTier.CRITICAL


class TestSupplierRiskAgentNodes:

    @pytest.mark.asyncio
    async def test_load_profile_generates_compliance_flags(self, agent):
        """OTD < 90% and defect rate > 2% should generate compliance flags."""
        state = {
            "supplier_id": "SUP-0001",
            "supplier_profile": {},
            "recent_news": [],
            "ml_risk_score": 0.0,
            "llm_risk_assessment": "",
            "llm_risk_score": 0.0,
            "final_risk_score": 0.0,
            "risk_tier": RiskTier.LOW,
            "risk_factors": [],
            "recommendations": [],
            "compliance_flags": [],
            "should_alert": False,
            "error": None,
        }
        result = await agent._load_supplier_profile(state)
        # Our mock profile has OTD=0.87 and defect=2.1 — both should flag
        assert len(result["compliance_flags"]) >= 2

    @pytest.mark.asyncio
    async def test_compute_final_score_blends_ml_and_llm(self, agent):
        """Final score should be 0.7*ML + 0.3*LLM."""
        state = {
            "supplier_id": "SUP-0001",
            "supplier_profile": {
                "on_time_delivery_rate": 0.95,
                "defect_rate_pct": 1.0,
                "dependency_concentration": 0.3,
                "geographic_risk": "low",
            },
            "recent_news": [],
            "ml_risk_score": 0.4,
            "llm_risk_assessment": "Moderate risk due to lead time variance.",
            "llm_risk_score": 0.5,
            "final_risk_score": 0.0,
            "risk_tier": "",
            "risk_factors": [],
            "recommendations": [],
            "compliance_flags": [],
            "should_alert": False,
            "error": None,
        }
        result = await agent._compute_final_score(state)
        expected = 0.7 * 0.4 + 0.3 * 0.5  # = 0.43
        assert abs(result["final_risk_score"] - expected) < 0.001
        assert result["risk_tier"] == RiskTier.MEDIUM

    @pytest.mark.asyncio
    async def test_should_alert_triggered_above_threshold(self, agent):
        """should_alert should be True when final score >= threshold (0.7)."""
        state = {
            "supplier_id": "SUP-CRITICAL",
            "supplier_profile": {
                "on_time_delivery_rate": 0.6,
                "defect_rate_pct": 8.0,
                "dependency_concentration": 0.9,
                "geographic_risk": "high",
            },
            "recent_news": [],
            "ml_risk_score": 0.85,
            "llm_risk_assessment": "Critical risk.",
            "llm_risk_score": 0.80,
            "final_risk_score": 0.0,
            "risk_tier": "",
            "risk_factors": [],
            "recommendations": [],
            "compliance_flags": [],
            "should_alert": False,
            "error": None,
        }
        result = await agent._compute_final_score(state)
        assert result["should_alert"] is True
        assert result["risk_tier"] == RiskTier.CRITICAL

    def test_parse_llm_score_extracts_value(self, agent):
        text = "Based on the assessment, RISK_SCORE: 0.65 seems appropriate."
        score = agent._parse_llm_score(text, fallback=0.5)
        assert score == 0.65

    def test_parse_llm_score_falls_back_on_missing(self, agent):
        text = "The supplier appears moderately risky."
        score = agent._parse_llm_score(text, fallback=0.42)
        assert score == 0.42
