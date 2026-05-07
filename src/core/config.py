"""
Application configuration using Pydantic Settings.
All values are loaded from environment variables / .env file.
"""

from enum import StrEnum
from functools import lru_cache
from typing import Annotated

from pydantic import AnyHttpUrl, Field, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────
    app_env: Environment = Environment.DEVELOPMENT
    app_name: str = "cortracker-scm-ai"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: LogLevel = LogLevel.INFO
    secret_key: str
    api_prefix: str = "/api/v1"
    allowed_origins: list[str] = ["http://localhost:3000"]

    # ── LLM ───────────────────────────────────────────────────
    openai_api_key: str
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_max_retries: int = 3
    openai_timeout_seconds: int = 30
    llm_temperature: float = 0.0
    llm_max_tokens: int = 2048

    # ── Database ──────────────────────────────────────────────
    database_url: str
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_echo: bool = False

    # ── Redis ─────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    redis_ttl_seconds: int = 3600
    redis_max_connections: int = 20

    # ── Kafka ─────────────────────────────────────────────────
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_consumer_group_id: str = "scm-ai-consumer"
    kafka_topic_supply_events: str = "scm.supply.events"
    kafka_topic_demand_signals: str = "scm.demand.signals"
    kafka_topic_alerts: str = "scm.alerts"
    kafka_auto_offset_reset: str = "earliest"

    # ── AWS ───────────────────────────────────────────────────
    aws_region: str = "us-east-1"
    aws_account_id: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    s3_bucket_name: str = "cortracker-scm-data"
    s3_prefix_processed: str = "processed/"
    s3_prefix_raw: str = "raw/"

    # ── Auth ──────────────────────────────────────────────────
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7
    api_key_header: str = "X-API-Key"

    # ── ML ────────────────────────────────────────────────────
    model_artifacts_path: str = "./artifacts/models"
    demand_forecast_horizon_days: int = 30
    demand_forecast_confidence_interval: float = 0.95
    supplier_risk_threshold: float = 0.7
    anomaly_detection_contamination: float = 0.05

    # ── Observability ─────────────────────────────────────────
    prometheus_enabled: bool = True
    prometheus_port: int = 9090
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "cortracker-scm-ai"
    sentry_dsn: str = ""

    # ── Feature Flags ─────────────────────────────────────────
    feature_supplier_risk_agent: bool = True
    feature_logistics_optimizer: bool = True
    feature_anomaly_detection: bool = True
    feature_real_time_streaming: bool = False

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",")]
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == Environment.PRODUCTION

    @property
    def is_development(self) -> bool:
        return self.app_env == Environment.DEVELOPMENT

    @property
    def kafka_bootstrap_servers_list(self) -> list[str]:
        return [s.strip() for s in self.kafka_bootstrap_servers.split(",")]


@lru_cache
def get_settings() -> AppSettings:
    """Cached settings singleton — import and call this everywhere."""
    return AppSettings()  # type: ignore[call-arg]


# Convenience alias
settings = get_settings()
