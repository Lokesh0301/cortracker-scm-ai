"""
Custom Exception Hierarchy for CorTracker SCM-AI
─────────────────────────────────────────────────
All domain exceptions inherit from SCMBaseError for consistent error handling.
"""


class SCMBaseError(Exception):
    """Base exception for all SCM-AI application errors."""
    status_code: int = 500
    error_code: str = "SCM_ERROR"


# ── Data Layer Exceptions ─────────────────────────────────────────────────────

class DataLayerError(SCMBaseError):
    """Raised when data fetch/write operations fail."""
    error_code = "DATA_LAYER_ERROR"


class InsufficientDataError(SCMBaseError):
    """Raised when there's not enough historical data for AI inference."""
    status_code = 400
    error_code = "INSUFFICIENT_DATA"


class DataValidationError(SCMBaseError):
    """Raised when incoming data fails validation checks."""
    status_code = 422
    error_code = "DATA_VALIDATION_ERROR"


# ── AI / Agent Exceptions ─────────────────────────────────────────────────────

class AgentError(SCMBaseError):
    """Raised when an AI agent workflow fails."""
    error_code = "AGENT_ERROR"


class LLMError(AgentError):
    """Raised when the LLM API call fails or returns unexpected output."""
    error_code = "LLM_ERROR"


class ModelInferenceError(AgentError):
    """Raised when ML model inference fails."""
    error_code = "MODEL_INFERENCE_ERROR"


class PromptValidationError(AgentError):
    """Raised when prompt construction fails validation."""
    status_code = 400
    error_code = "PROMPT_VALIDATION_ERROR"


# ── Infrastructure Exceptions ─────────────────────────────────────────────────

class CacheError(SCMBaseError):
    """Raised on Redis cache failures."""
    error_code = "CACHE_ERROR"


class StreamingError(SCMBaseError):
    """Raised on Kafka producer/consumer failures."""
    error_code = "STREAMING_ERROR"


class StorageError(SCMBaseError):
    """Raised on S3 / object storage failures."""
    error_code = "STORAGE_ERROR"


# ── Auth Exceptions ───────────────────────────────────────────────────────────

class AuthenticationError(SCMBaseError):
    """Raised when API key or JWT validation fails."""
    status_code = 401
    error_code = "AUTHENTICATION_ERROR"


class AuthorizationError(SCMBaseError):
    """Raised when a user lacks permission for an action."""
    status_code = 403
    error_code = "AUTHORIZATION_ERROR"
