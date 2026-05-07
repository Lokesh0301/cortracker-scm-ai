"""
CorTracker SCM-AI — FastAPI Application Entry Point
"""

import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import ORJSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from src.api.middleware.auth import APIKeyMiddleware
from src.api.middleware.logging import RequestLoggingMiddleware
from src.api.routes import demand_forecast, inventory, logistics, supplier
from src.core.config import settings
from src.core.database import close_db, init_db
from src.utils.logger import setup_logging
from src.utils.metrics import setup_metrics

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown lifecycle."""
    # ── Startup ──────────────────────────────────────────────
    setup_logging(level=settings.log_level)
    logger.info(
        "Starting CorTracker SCM-AI",
        version=settings.app_version,
        env=settings.app_env,
    )

    await init_db()
    logger.info("Database connection pool initialized")

    yield  # Application is running

    # ── Shutdown ─────────────────────────────────────────────
    logger.info("Shutting down SCM-AI gracefully")
    await close_db()


def create_application() -> FastAPI:
    """Application factory — creates and configures the FastAPI app."""
    app = FastAPI(
        title="CorTracker SCM-AI",
        description="AI-Powered Supply Chain Management Platform",
        version=settings.app_version,
        docs_url=f"{settings.api_prefix}/docs" if not settings.is_production else None,
        redoc_url=f"{settings.api_prefix}/redoc" if not settings.is_production else None,
        openapi_url=f"{settings.api_prefix}/openapi.json",
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
    )

    # ── Middleware (order matters — outermost is processed last) ──
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Prometheus metrics ────────────────────────────────────
    if settings.prometheus_enabled:
        Instrumentator(
            should_group_status_codes=True,
            should_ignore_untemplated=True,
            should_respect_env_var=True,
            should_instrument_requests_inprogress=True,
            inprogress_labels=True,
        ).instrument(app).expose(app, include_in_schema=False, tags=["observability"])

    # ── Routers ───────────────────────────────────────────────
    prefix = settings.api_prefix
    app.include_router(demand_forecast.router, prefix=prefix, tags=["Demand Forecast"])
    app.include_router(supplier.router, prefix=prefix, tags=["Supplier Risk"])
    app.include_router(logistics.router, prefix=prefix, tags=["Logistics"])
    app.include_router(inventory.router, prefix=prefix, tags=["Inventory"])

    # ── Health & readiness probes ─────────────────────────────
    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": settings.app_version}

    @app.get("/ready", include_in_schema=False)
    async def readiness() -> dict[str, str]:
        # TODO: add DB + Redis ping checks
        return {"status": "ready"}

    return app


app = create_application()


def start() -> None:
    """Entry point for the `scm-api` CLI command defined in pyproject.toml."""
    uvicorn.run(
        "src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_config=None,  # structlog handles logging
        access_log=False,
        workers=1 if settings.is_development else 4,
    )


if __name__ == "__main__":
    start()
