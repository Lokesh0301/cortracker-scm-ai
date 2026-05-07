"""
Supplier Risk Assessment Prompt Templates
──────────────────────────────────────────
Prompt version: v1.3
"""

from __future__ import annotations
from typing import Any

SUPPLIER_RISK_SYSTEM_PROMPT = """
You are an expert supply chain risk analyst AI at CorTracker. You assess supplier risk by 
synthesizing quantitative ML scores, operational metrics, compliance data, and unstructured 
market signals.

Your risk score must be output in the exact format: RISK_SCORE: 0.XX
This is machine-parsed — do not deviate from this format.

Risk scoring rubric:
  0.00–0.29 → Low risk    (no action needed)
  0.30–0.54 → Medium risk (monitor closely)
  0.55–0.74 → High risk   (mitigation required)
  0.75–1.00 → Critical    (immediate escalation)

Be objective and data-driven. Explain your reasoning transparently.
""".strip()


def build_supplier_risk_prompt(
    supplier_profile: dict[str, Any],
    ml_risk_score: float,
    recent_news: list[str],
    compliance_flags: list[str],
) -> str:
    news_block = "\n".join(f"  - {n}" for n in recent_news) if recent_news else "  No recent news."
    flags_block = "\n".join(f"  ⚠ {f}" for f in compliance_flags) if compliance_flags else "  No compliance flags."

    return f"""
## Supplier Risk Assessment

### Supplier Profile
- Supplier ID: {supplier_profile.get("supplier_id", "N/A")}
- On-Time Delivery Rate: {supplier_profile.get("on_time_delivery_rate", 0):.0%}
- Defect Rate: {supplier_profile.get("defect_rate_pct", 0):.1f}%
- Avg Lead Time: {supplier_profile.get("avg_lead_time_days", 0)} days (σ: ±{supplier_profile.get("lead_time_variance_days", 0)} days)
- Years in Business: {supplier_profile.get("years_in_business", 0)}
- Financial Stability Score: {supplier_profile.get("financial_stability_score", 0):.2f} / 1.0
- Geographic Risk: {supplier_profile.get("geographic_risk", "unknown").capitalize()}
- Spend Concentration: {supplier_profile.get("dependency_concentration", 0):.0%} of total category spend
- Open Disputes: {supplier_profile.get("open_disputes", 0)}
- Contract Compliance: {supplier_profile.get("contract_compliance_score", 0):.0%}

### ML Risk Score (Structured Model)
{ml_risk_score:.3f} / 1.0

### Compliance Flags
{flags_block}

### Recent News & Market Signals
{news_block}

---

Please provide:
1. Your overall risk assessment (2-3 sentences)
2. Top 3 risk drivers in order of severity
3. RISK_SCORE: [0.00–1.00]
4. Immediate recommended actions
""".strip()
