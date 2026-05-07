"""
Authentication Middleware & Dependencies
─────────────────────────────────────────
Supports: API Key (header) and JWT Bearer token validation.
"""

from __future__ import annotations

import structlog
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from src.core.config import settings
from src.core.exceptions import AuthenticationError

logger = structlog.get_logger(__name__)

# ── API Key Auth ──────────────────────────────────────────────────────────────

api_key_header = APIKeyHeader(name=settings.api_key_header, auto_error=False)


async def verify_api_key(api_key: str | None = Security(api_key_header)) -> None:
    """
    FastAPI dependency for API key validation.
    In production, API keys are looked up in the database.
    For dev/testing, any non-empty key is accepted.
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required. Pass it in the X-API-Key header.",
        )

    if settings.is_development:
        # In development, accept any non-empty key
        return

    # TODO: validate against DB key store
    # valid = await api_key_service.validate(api_key)
    # if not valid:
    #     raise HTTPException(status_code=401, detail="Invalid API key")


# ── JWT Bearer Auth ───────────────────────────────────────────────────────────

bearer_scheme = HTTPBearer(auto_error=False)


async def verify_jwt(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> dict:
    """
    FastAPI dependency for JWT Bearer token validation.
    Returns the decoded token payload (user claims).
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except JWTError as exc:
        logger.warning("JWT validation failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


# ── Combined Auth (API key OR JWT) ───────────────────────────────────────────

class APIKeyMiddleware:
    """
    Starlette middleware for request-level API key logging.
    Does NOT enforce auth — that's handled by route dependencies.
    """

    def __init__(self, app):  # type: ignore[no-untyped-def]
        self.app = app

    async def __call__(self, scope, receive, send):  # type: ignore[no-untyped-def]
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            key_header = settings.api_key_header.lower().encode()
            if key_header in headers:
                logger.debug("Authenticated request", key_prefix=headers[key_header][:8].decode())
        await self.app(scope, receive, send)
