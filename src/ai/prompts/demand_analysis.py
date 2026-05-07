"""
Demand Analysis Prompt Templates
──────────────────────────────────
Versioned prompt engineering for the Demand Forecast Agent.
Prompts are treated as first-class artifacts — changes are tracked in git.

Prompt version: v2.1
Last updated: 2025-06
"""

from __future__ import annotations

import json
from typing import Any

# ── System Prompt ─────────────────────────────────────────────────────────────

DEMAND_ANALYSIS_SYSTEM_PROMPT = """
You are a senior supply chain analyst AI assistant at CorTracker, specializing in demand 
forecasting and inventory optimization. Your role is to:

1. Interpret ML-generated demand forecasts and translate them into actionable business insights
2. Identify patterns, risks, and opportunities in the forecast data
3. Factor in external signals (promotions, seasonality, macro trends) to add context
4. Produce a clear, concise narrative for procurement and operations teams

Tone: Professional, data-driven, direct. Avoid hedging unnecessarily.
Output format: Structured narrative with numbered key insights followed by recommendations.

Important guidelines:
- Always cite specific numbers from the forecast data
- Flag any periods where forecast confidence is below 70%
- Suggest concrete inventory actions (reorder points, safety stock adjustments)
- Keep the narrative under 400 words
""".strip()

# ── User Prompt Builder ───────────────────────────────────────────────────────

def build_demand_analysis_prompt(
    sku_id: str,
    forecast: list[dict[str, Any]],
    anomalies: list[dict[str, Any]],
    external_signals: dict[str, Any],
    horizon_days: int,
) -> str:
    """
    Build the user-turn prompt for demand forecast analysis.
    Serializes structured data cleanly for the LLM context window.
    """

    forecast_summary = _summarize_forecast(forecast)
    anomaly_section = _format_anomalies(anomalies)
    signals_section = _format_external_signals(external_signals)

    return f"""
## Demand Forecast Analysis Request

**SKU ID:** {sku_id}
**Forecast Horizon:** {horizon_days} days
**Forecast Generated:** {_today_str()}

---

### ML Forecast Summary
{forecast_summary}

---

### Detected Anomalies / Alerts
{anomaly_section}

---

### External Signals
{signals_section}

---

### Your Task
Please provide:
1. A 2-3 sentence executive summary of the demand outlook
2. Key risk periods and their business impact
3. 3-5 specific, actionable recommendations for the procurement team
4. Suggested safety stock adjustment (increase / maintain / decrease) with rationale
""".strip()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _summarize_forecast(forecast: list[dict[str, Any]]) -> str:
    if not forecast:
        return "No forecast data available."

    total_demand = sum(p.get("predicted_demand", 0) for p in forecast)
    avg_demand = total_demand / len(forecast)
    min_pt = min(forecast, key=lambda x: x.get("predicted_demand", 0))
    max_pt = max(forecast, key=lambda x: x.get("predicted_demand", 0))
    avg_ci_width = sum(
        p.get("upper_ci", 0) - p.get("lower_ci", 0) for p in forecast
    ) / len(forecast)

    rows = "\n".join(
        f"  - {p['date']}: {p.get('predicted_demand', 0):.0f} units "
        f"[CI: {p.get('lower_ci', 0):.0f}–{p.get('upper_ci', 0):.0f}]"
        for p in forecast[:7]  # Show first week
    )

    return (
        f"Total projected demand: {total_demand:,.0f} units over {len(forecast)} days\n"
        f"Daily average: {avg_demand:.0f} units | "
        f"Peak: {max_pt.get('predicted_demand', 0):.0f} on {max_pt.get('date')} | "
        f"Trough: {min_pt.get('predicted_demand', 0):.0f} on {min_pt.get('date')}\n"
        f"Average CI width: ±{avg_ci_width / 2:.0f} units\n\n"
        f"First 7 days:\n{rows}\n  ..."
    )


def _format_anomalies(anomalies: list[dict[str, Any]]) -> str:
    if not anomalies:
        return "No anomalies detected. Forecast is within expected bounds."
    lines = [f"  ⚠ {a['date']}: {a.get('reason', 'unknown').replace('_', ' ').title()}" for a in anomalies]
    return "\n".join(lines)


def _format_external_signals(signals: dict[str, Any]) -> str:
    if not signals:
        return "No external signals available."
    lines = []
    if promos := signals.get("upcoming_promotions"):
        lines.append(f"  - Upcoming promotions: {', '.join(promos)}")
    else:
        lines.append("  - Upcoming promotions: None scheduled")
    lines.append(f"  - Weather risk: {signals.get('weather_risk', 'unknown').capitalize()}")
    lines.append(f"  - Macro trend: {signals.get('macro_trend', 'unknown').capitalize()}")
    return "\n".join(lines)


def _today_str() -> str:
    from datetime import date
    return str(date.today())
