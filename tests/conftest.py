"""
Shared pytest fixtures for all test suites.
"""

import asyncio
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport


# ── Event Loop ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop_policy():
    """Use default asyncio event loop policy."""
    return asyncio.DefaultEventLoopPolicy()


# ── App Fixtures ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def app():
    """Create the FastAPI application with mocked dependencies."""
    with patch("src.core.database.init_db", new_callable=AsyncMock), \
         patch("src.core.database.close_db", new_callable=AsyncMock):
        from src.api.main import create_application
        return create_application()


@pytest.fixture
def client(app) -> Generator:
    """Synchronous test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
async def async_client(app) -> AsyncGenerator:
    """Async test client for testing async endpoints."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": "test-api-key"},
    ) as client:
        yield client


# ── Settings Override ──────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def override_settings(monkeypatch):
    """Override settings for all tests."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-tests-only")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-placeholder")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/test_db")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/1")


# ── Mock LLM ──────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_llm():
    """Mock LLM that returns a deterministic response."""
    mock = MagicMock()
    mock.ainvoke = AsyncMock(return_value=MagicMock(
        content="Mocked LLM response. RISK_SCORE: 0.45"
    ))
    return mock


# ── Sample Data ───────────────────────────────────────────────────────────────

@pytest.fixture
def sample_supplier_profile():
    return {
        "supplier_id": "SUP-TEST",
        "on_time_delivery_rate": 0.92,
        "defect_rate_pct": 1.5,
        "avg_lead_time_days": 12,
        "lead_time_variance_days": 2,
        "years_in_business": 10,
        "financial_stability_score": 0.80,
        "geographic_risk": "low",
        "dependency_concentration": 0.25,
        "open_disputes": 0,
        "contract_compliance_score": 0.95,
    }


@pytest.fixture
def sample_forecast():
    from datetime import date, timedelta
    today = date.today()
    return [
        {
            "date": str(today + timedelta(days=i + 1)),
            "predicted_demand": 500.0 + i * 2,
            "lower_ci": 450.0 + i,
            "upper_ci": 550.0 + i,
            "historical_avg": 495.0,
        }
        for i in range(7)
    ]
