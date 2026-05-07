"""
Demand Forecast Agent
─────────────────────
LangGraph-based agentic workflow that:
  1. Retrieves historical demand data and external signals (weather, promotions, macro)
  2. Runs the ML time-series forecaster
  3. Uses an LLM to generate a narrative explanation with confidence commentary
  4. Detects anomalies and raises alerts if thresholds are breached

Usage:
    agent = DemandForecastAgent()
    result = await agent.run(DemandForecastInput(sku_id="SKU-001", horizon_days=30))
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, TypedDict

import structlog
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from src.ai.models.demand_forecaster import DemandForecaster
from src.ai.prompts.demand_analysis import (
    DEMAND_ANALYSIS_SYSTEM_PROMPT,
    build_demand_analysis_prompt,
)
from src.core.config import settings
from src.core.exceptions import AgentError, InsufficientDataError

logger = structlog.get_logger(__name__)


# ── State ─────────────────────────────────────────────────────────────────────

class DemandForecastState(TypedDict):
    sku_id: str
    horizon_days: int
    historical_data: list[dict[str, Any]]
    external_signals: dict[str, Any]
    ml_forecast: list[dict[str, Any]]         # [{date, predicted_demand, lower_ci, upper_ci}]
    anomalies: list[dict[str, Any]]
    llm_analysis: str
    confidence_score: float
    alerts: list[str]
    error: str | None


# ── Input / Output schemas ─────────────────────────────────────────────────────

@dataclass
class DemandForecastInput:
    sku_id: str
    horizon_days: int = 30
    include_external_signals: bool = True


@dataclass
class DemandForecastOutput:
    sku_id: str
    forecast: list[dict[str, Any]]
    narrative: str
    confidence_score: float
    alerts: list[str]
    horizon_days: int


# ── Agent Nodes ───────────────────────────────────────────────────────────────

class DemandForecastAgent:
    """
    Multi-step LangGraph agent for demand forecasting.

    Graph topology:
        fetch_data → run_ml_forecast → detect_anomalies → generate_narrative → END
    """

    def __init__(self) -> None:
        self.llm = ChatOpenAI(
            model=settings.openai_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            api_key=settings.openai_api_key,
            max_retries=settings.openai_max_retries,
            timeout=settings.openai_timeout_seconds,
        )
        self.forecaster = DemandForecaster()
        self._graph = self._build_graph()

    # ── Graph builder ─────────────────────────────────────────

    def _build_graph(self) -> Any:
        workflow = StateGraph(DemandForecastState)

        workflow.add_node("fetch_data", self._fetch_data)
        workflow.add_node("run_ml_forecast", self._run_ml_forecast)
        workflow.add_node("detect_anomalies", self._detect_anomalies)
        workflow.add_node("generate_narrative", self._generate_narrative)

        workflow.set_entry_point("fetch_data")
        workflow.add_edge("fetch_data", "run_ml_forecast")
        workflow.add_edge("run_ml_forecast", "detect_anomalies")
        workflow.add_edge("detect_anomalies", "generate_narrative")
        workflow.add_edge("generate_narrative", END)

        return workflow.compile()

    # ── Node implementations ──────────────────────────────────

    async def _fetch_data(self, state: DemandForecastState) -> DemandForecastState:
        """Fetch historical demand and external signals from data layer."""
        log = logger.bind(sku_id=state["sku_id"], node="fetch_data")
        log.info("Fetching historical demand data")

        try:
            # TODO: replace with actual DB/S3 connector calls
            # from src.data.connectors.s3_connector import S3Connector
            # historical_data = await S3Connector().get_demand_history(state["sku_id"])
            historical_data = self._mock_historical_data(state["sku_id"])

            external_signals: dict[str, Any] = {}
            # TODO: fetch weather, promotional calendar, macro indicators
            external_signals = {
                "upcoming_promotions": [],
                "weather_risk": "low",
                "macro_trend": "stable",
            }

            log.info("Data fetched", records=len(historical_data))
            return {**state, "historical_data": historical_data, "external_signals": external_signals}

        except Exception as exc:
            log.error("Failed to fetch data", error=str(exc))
            raise AgentError(f"Data fetch failed for SKU {state['sku_id']}") from exc

    async def _run_ml_forecast(self, state: DemandForecastState) -> DemandForecastState:
        """Run the ML time-series forecasting model."""
        log = logger.bind(sku_id=state["sku_id"], node="run_ml_forecast")
        log.info("Running ML forecast", horizon_days=state["horizon_days"])

        if len(state["historical_data"]) < 30:
            raise InsufficientDataError(
                f"Need at least 30 days of history for SKU {state['sku_id']}, "
                f"got {len(state['historical_data'])}"
            )

        forecast = await self.forecaster.predict(
            historical_data=state["historical_data"],
            horizon_days=state["horizon_days"],
            confidence_interval=settings.demand_forecast_confidence_interval,
        )

        log.info("Forecast complete", periods=len(forecast))
        return {**state, "ml_forecast": forecast}

    async def _detect_anomalies(self, state: DemandForecastState) -> DemandForecastState:
        """Detect anomalous forecast periods and generate alerts."""
        log = logger.bind(sku_id=state["sku_id"], node="detect_anomalies")
        anomalies: list[dict[str, Any]] = []
        alerts: list[str] = []

        for point in state["ml_forecast"]:
            ci_width = point["upper_ci"] - point["lower_ci"]
            uncertainty_pct = ci_width / max(point["predicted_demand"], 1)

            if uncertainty_pct > 0.5:
                anomalies.append({"date": point["date"], "reason": "high_uncertainty"})
                alerts.append(
                    f"High forecast uncertainty on {point['date']} "
                    f"(CI width: {ci_width:.0f} units)"
                )

            if point["predicted_demand"] > point.get("historical_avg", float("inf")) * 2:
                anomalies.append({"date": point["date"], "reason": "demand_spike"})
                alerts.append(f"Demand spike detected on {point['date']}")

        log.info("Anomaly detection complete", anomalies=len(anomalies), alerts=len(alerts))
        return {**state, "anomalies": anomalies, "alerts": alerts}

    async def _generate_narrative(self, state: DemandForecastState) -> DemandForecastState:
        """Use LLM to generate a human-readable forecast narrative."""
        log = logger.bind(sku_id=state["sku_id"], node="generate_narrative")
        log.info("Generating LLM narrative")

        prompt = build_demand_analysis_prompt(
            sku_id=state["sku_id"],
            forecast=state["ml_forecast"],
            anomalies=state["anomalies"],
            external_signals=state["external_signals"],
            horizon_days=state["horizon_days"],
        )

        messages = [
            SystemMessage(content=DEMAND_ANALYSIS_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]

        response = await self.llm.ainvoke(messages)
        narrative = response.content if isinstance(response.content, str) else ""

        # Derive an overall confidence score from CI widths
        avg_uncertainty = sum(
            (p["upper_ci"] - p["lower_ci"]) / max(p["predicted_demand"], 1)
            for p in state["ml_forecast"]
        ) / max(len(state["ml_forecast"]), 1)
        confidence_score = max(0.0, min(1.0, 1.0 - avg_uncertainty))

        log.info("Narrative generated", confidence_score=round(confidence_score, 3))
        return {**state, "llm_analysis": narrative, "confidence_score": confidence_score}

    # ── Public interface ──────────────────────────────────────

    async def run(self, input_data: DemandForecastInput) -> DemandForecastOutput:
        """Execute the full demand forecast agentic workflow."""
        logger.info(
            "DemandForecastAgent started",
            sku_id=input_data.sku_id,
            horizon_days=input_data.horizon_days,
        )

        initial_state: DemandForecastState = {
            "sku_id": input_data.sku_id,
            "horizon_days": input_data.horizon_days,
            "historical_data": [],
            "external_signals": {},
            "ml_forecast": [],
            "anomalies": [],
            "llm_analysis": "",
            "confidence_score": 0.0,
            "alerts": [],
            "error": None,
        }

        final_state = await self._graph.ainvoke(initial_state)

        return DemandForecastOutput(
            sku_id=final_state["sku_id"],
            forecast=final_state["ml_forecast"],
            narrative=final_state["llm_analysis"],
            confidence_score=final_state["confidence_score"],
            alerts=final_state["alerts"],
            horizon_days=final_state["horizon_days"],
        )

    # ── Helpers ───────────────────────────────────────────────

    @staticmethod
    def _mock_historical_data(sku_id: str) -> list[dict[str, Any]]:
        """Placeholder — replace with real DB query."""
        import random
        random.seed(hash(sku_id) % 10000)
        base = 500
        return [
            {
                "date": str(date.today() - timedelta(days=90 - i)),
                "demand": int(base + random.gauss(0, 50)),
            }
            for i in range(90)
        ]
