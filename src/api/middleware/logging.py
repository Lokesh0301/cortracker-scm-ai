"""
Request Logging Middleware
───────────────────────────
Logs all HTTP requests with timing, status, and trace IDs using structlog.
"""

from __future__ import annotations

import time
import uuid
from typing import Callable

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = structlog.get_logger(__name__)

EXCLUDED_PATHS = {"/health", "/ready", "/metrics"}


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in EXCLUDED_PATHS:
            return await call_next(request)

        trace_id = request.headers.get("X-Trace-ID", str(uuid.uuid4()))
        request.state.trace_id = trace_id
        start_time = time.perf_counter()

        bound_logger = logger.bind(
            trace_id=trace_id,
            method=request.method,
            path=request.url.path,
            client_ip=request.client.host if request.client else "unknown",
        )

        bound_logger.info("Request started")

        try:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000

            log_fn = bound_logger.warning if response.status_code >= 400 else bound_logger.info
            log_fn(
                "Request completed",
                status_code=response.status_code,
                duration_ms=round(duration_ms, 2),
            )

            response.headers["X-Trace-ID"] = trace_id
            response.headers["X-Response-Time-Ms"] = str(round(duration_ms, 2))
            return response

        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000
            bound_logger.error(
                "Request failed with exception",
                error=str(exc),
                duration_ms=round(duration_ms, 2),
            )
            raise
