"""
Custom Prometheus Metrics
──────────────────────────
Application-level metrics beyond the default FastAPI instrumentation.
"""

from prometheus_client import Counter, Gauge, Histogram

# ── AI Agent Metrics ──────────────────────────────────────────────────────────

FORECAST_REQUESTS_TOTAL = Counter(
    "scm_demand_forecast_requests_total",
    "Total number of demand forecast requests",
    ["sku_id", "status"],
)

FORECAST_CONFIDENCE_SCORE = Histogram(
    "scm_demand_forecast_confidence_score",
    "Distribution of demand forecast confidence scores",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

SUPPLIER_RISK_SCORES = Histogram(
    "scm_supplier_risk_scores",
    "Distribution of supplier risk scores",
    labelnames=["risk_tier"],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

SUPPLIER_ALERTS_TOTAL = Counter(
    "scm_supplier_alerts_total",
    "Total supplier risk alerts triggered",
    ["risk_tier"],
)

# ── LLM Metrics ───────────────────────────────────────────────────────────────

LLM_LATENCY_SECONDS = Histogram(
    "scm_llm_latency_seconds",
    "LLM API call latency",
    labelnames=["model", "agent"],
    buckets=[0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 30.0],
)

LLM_TOKENS_USED = Counter(
    "scm_llm_tokens_total",
    "Total LLM tokens consumed",
    ["model", "token_type"],  # token_type: prompt | completion
)

LLM_ERRORS_TOTAL = Counter(
    "scm_llm_errors_total",
    "Total LLM API errors",
    ["model", "error_type"],
)

# ── Infrastructure Metrics ────────────────────────────────────────────────────

KAFKA_MESSAGES_CONSUMED = Counter(
    "scm_kafka_messages_consumed_total",
    "Total Kafka messages consumed",
    ["topic"],
)

KAFKA_LAG = Gauge(
    "scm_kafka_consumer_lag",
    "Kafka consumer lag by topic",
    ["topic"],
)

CACHE_HITS = Counter(
    "scm_cache_hits_total",
    "Redis cache hits",
    ["cache_type"],
)

CACHE_MISSES = Counter(
    "scm_cache_misses_total",
    "Redis cache misses",
    ["cache_type"],
)


def setup_metrics() -> None:
    """Called at application startup to initialize metrics."""
    # Metrics are initialized at import time; this is a hook for any
    # additional setup (e.g. pushing to a pushgateway in batch jobs)
    pass
