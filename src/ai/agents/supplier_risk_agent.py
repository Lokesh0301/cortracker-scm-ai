"""
Supplier Risk Agent
───────────────────
Scores suppliers on a 0-1 risk scale using:
  - ML gradient boosting model (structured supplier features)
  - LLM reasoning layer (unstructured news, reviews, financial signals)
  - Rule-based compliance checks (on-time delivery, defect rate SLAs)

High risk (score > threshold) → triggers automatic procurement alert.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, TypedDict

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from src.ai.models.supplier_scorer import SupplierScorer
from src.ai.prompts.supplier_risk import (
    SUPPLIER_RISK_SYSTEM_PROMPT,
    build_supplier_risk_prompt,
)
from src.core.config import settings
from src.core.exceptions import AgentError

logger = structlog.get_logger(__name__)


class RiskTier(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


def _score_to_tier(score: float) -> RiskTier:
    if score < 0.3:
        return RiskTier.LOW
    elif score < 0.55:
        return RiskTier.MEDIUM
    elif score < 0.75:
        return RiskTier.HIGH
    return RiskTier.CRITICAL


# ── State ─────────────────────────────────────────────────────────────────────

class SupplierRiskState(TypedDict):
    supplier_id: str
    supplier_profile: dict[str, Any]          # structured features
    recent_news: list[str]                     # unstructured text signals
    ml_risk_score: float
    llm_risk_assessment: str
    llm_risk_score: float
    final_risk_score: float
    risk_tier: str
    risk_factors: list[str]
    recommendations: list[str]
    compliance_flags: list[str]
    should_alert: bool
    error: str | None


# ── I/O schemas ───────────────────────────────────────────────────────────────

@dataclass
class SupplierRiskInput:
    supplier_id: str
    include_news_signals: bool = True


@dataclass
class SupplierRiskOutput:
    supplier_id: str
    risk_score: float                          # 0 = safe, 1 = critical
    risk_tier: RiskTier
    risk_factors: list[str]
    recommendations: list[str]
    compliance_flags: list[str]
    llm_assessment: str
    should_alert: bool


# ── Agent ─────────────────────────────────────────────────────────────────────

class SupplierRiskAgent:
    """
    LangGraph agentic workflow for supplier risk scoring.

    Graph:
        load_supplier_profile → run_ml_scoring → fetch_news_signals
            → llm_risk_reasoning → compute_final_score → END
    """

    def __init__(self) -> None:
        self.llm = ChatOpenAI(
            model=settings.openai_model,
            temperature=0.1,
            api_key=settings.openai_api_key,
            max_retries=settings.openai_max_retries,
        )
        self.ml_scorer = SupplierScorer()
        self._graph = self._build_graph()

    def _build_graph(self) -> Any:
        wf = StateGraph(SupplierRiskState)
        wf.add_node("load_supplier_profile", self._load_supplier_profile)
        wf.add_node("run_ml_scoring", self._run_ml_scoring)
        wf.add_node("fetch_news_signals", self._fetch_news_signals)
        wf.add_node("llm_risk_reasoning", self._llm_risk_reasoning)
        wf.add_node("compute_final_score", self._compute_final_score)

        wf.set_entry_point("load_supplier_profile")
        wf.add_edge("load_supplier_profile", "run_ml_scoring")
        wf.add_edge("run_ml_scoring", "fetch_news_signals")
        wf.add_edge("fetch_news_signals", "llm_risk_reasoning")
        wf.add_edge("llm_risk_reasoning", "compute_final_score")
        wf.add_edge("compute_final_score", END)
        return wf.compile()

    # ── Nodes ─────────────────────────────────────────────────

    async def _load_supplier_profile(self, state: SupplierRiskState) -> SupplierRiskState:
        log = logger.bind(supplier_id=state["supplier_id"], node="load_supplier_profile")
        log.info("Loading supplier profile")

        # TODO: replace with DB lookup
        profile = {
            "supplier_id": state["supplier_id"],
            "on_time_delivery_rate": 0.87,
            "defect_rate_pct": 2.1,
            "avg_lead_time_days": 14,
            "lead_time_variance_days": 4,
            "years_in_business": 8,
            "financial_stability_score": 0.72,
            "geographic_risk": "medium",      # natural disaster / geopolitical
            "dependency_concentration": 0.6,  # % of our spend with this supplier
            "certifications": ["ISO9001", "ISO14001"],
            "open_disputes": 1,
            "contract_compliance_score": 0.91,
        }

        compliance_flags = []
        if profile["on_time_delivery_rate"] < 0.9:
            compliance_flags.append(
                f"OTD below SLA: {profile['on_time_delivery_rate']:.0%} (threshold: 90%)"
            )
        if profile["defect_rate_pct"] > 2.0:
            compliance_flags.append(
                f"Defect rate above SLA: {profile['defect_rate_pct']}% (threshold: 2.0%)"
            )
        if profile["open_disputes"] > 0:
            compliance_flags.append(f"{profile['open_disputes']} open dispute(s) on record")

        log.info("Profile loaded", compliance_flags=len(compliance_flags))
        return {**state, "supplier_profile": profile, "compliance_flags": compliance_flags}

    async def _run_ml_scoring(self, state: SupplierRiskState) -> SupplierRiskState:
        log = logger.bind(supplier_id=state["supplier_id"], node="run_ml_scoring")
        log.info("Running ML risk scorer")

        score = await self.ml_scorer.score(state["supplier_profile"])
        log.info("ML score computed", ml_risk_score=round(score, 3))
        return {**state, "ml_risk_score": score}

    async def _fetch_news_signals(self, state: SupplierRiskState) -> SupplierRiskState:
        log = logger.bind(supplier_id=state["supplier_id"], node="fetch_news_signals")
        log.info("Fetching news/market signals")

        # TODO: integrate web search or news API (e.g. Bing News, GDELT)
        recent_news: list[str] = [
            "Supplier reported minor quality control issues in Q2 2025 audit.",
            "Port congestion in supplier region causing 5-7 day delays.",
        ]

        log.info("News signals fetched", count=len(recent_news))
        return {**state, "recent_news": recent_news}

    async def _llm_risk_reasoning(self, state: SupplierRiskState) -> SupplierRiskState:
        log = logger.bind(supplier_id=state["supplier_id"], node="llm_risk_reasoning")
        log.info("Running LLM risk reasoning")

        prompt = build_supplier_risk_prompt(
            supplier_profile=state["supplier_profile"],
            ml_risk_score=state["ml_risk_score"],
            recent_news=state["recent_news"],
            compliance_flags=state["compliance_flags"],
        )

        response = await self.llm.ainvoke([
            SystemMessage(content=SUPPLIER_RISK_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ])

        assessment = response.content if isinstance(response.content, str) else ""
        # Parse LLM-estimated score from structured output (simplified)
        llm_score = self._parse_llm_score(assessment, fallback=state["ml_risk_score"])

        log.info("LLM assessment complete", llm_risk_score=round(llm_score, 3))
        return {**state, "llm_risk_assessment": assessment, "llm_risk_score": llm_score}

    async def _compute_final_score(self, state: SupplierRiskState) -> SupplierRiskState:
        """Blend ML and LLM scores (70/30 weighted ensemble)."""
        final_score = 0.7 * state["ml_risk_score"] + 0.3 * state["llm_risk_score"]
        tier = _score_to_tier(final_score)
        should_alert = final_score >= settings.supplier_risk_threshold

        risk_factors = self._extract_risk_factors(state)
        recommendations = self._generate_recommendations(tier, state)

        logger.info(
            "Final risk score computed",
            supplier_id=state["supplier_id"],
            final_score=round(final_score, 3),
            tier=tier,
            should_alert=should_alert,
        )

        return {
            **state,
            "final_risk_score": final_score,
            "risk_tier": tier,
            "risk_factors": risk_factors,
            "recommendations": recommendations,
            "should_alert": should_alert,
        }

    # ── Helpers ───────────────────────────────────────────────

    @staticmethod
    def _parse_llm_score(text: str, fallback: float) -> float:
        """Extract numeric risk score from LLM output (expects format: 'RISK_SCORE: 0.XX')."""
        import re
        match = re.search(r"RISK_SCORE:\s*(0\.\d+|1\.0)", text)
        if match:
            return float(match.group(1))
        return fallback

    @staticmethod
    def _extract_risk_factors(state: SupplierRiskState) -> list[str]:
        factors = []
        p = state["supplier_profile"]
        if p["on_time_delivery_rate"] < 0.9:
            factors.append("Low on-time delivery rate")
        if p["defect_rate_pct"] > 2.0:
            factors.append("Above-threshold defect rate")
        if p["dependency_concentration"] > 0.5:
            factors.append("High supplier concentration risk")
        if p["geographic_risk"] in ("high", "critical"):
            factors.append(f"Geographic risk: {p['geographic_risk']}")
        if state["recent_news"]:
            factors.append("Adverse news/market signals detected")
        return factors

    @staticmethod
    def _generate_recommendations(tier: RiskTier, state: SupplierRiskState) -> list[str]:
        recs: list[str] = []
        if tier in (RiskTier.HIGH, RiskTier.CRITICAL):
            recs.append("Initiate secondary supplier qualification immediately")
            recs.append("Increase safety stock buffer for affected SKUs")
            recs.append("Schedule executive-level supplier business review")
        if tier == RiskTier.CRITICAL:
            recs.append("Activate contingency procurement plan")
        if state["supplier_profile"]["on_time_delivery_rate"] < 0.9:
            recs.append("Include OTD improvement milestones in next contract renewal")
        return recs

    async def run(self, input_data: SupplierRiskInput) -> SupplierRiskOutput:
        initial_state: SupplierRiskState = {
            "supplier_id": input_data.supplier_id,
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

        final = await self._graph.ainvoke(initial_state)
        return SupplierRiskOutput(
            supplier_id=final["supplier_id"],
            risk_score=final["final_risk_score"],
            risk_tier=RiskTier(final["risk_tier"]),
            risk_factors=final["risk_factors"],
            recommendations=final["recommendations"],
            compliance_flags=final["compliance_flags"],
            llm_assessment=final["llm_risk_assessment"],
            should_alert=final["should_alert"],
        )
