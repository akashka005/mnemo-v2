"""Structured domain exceptions for MNEMO v2."""

from __future__ import annotations

from typing import Any, Dict, Optional


class MnemoError(Exception):
    """Base structured error for MNEMO v2."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "MNEMO_ERROR",
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(MnemoError):
    """Raised when a requested entity, fact, conflict, decision, or event does not exist."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            f"{resource} '{identifier}' was not found.",
            code="NOT_FOUND",
            status_code=404,
            details={"resource": resource, "id": identifier},
        )


class ConflictResolutionError(MnemoError):
    """Raised when a conflict cannot be resolved in its current state."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="CONFLICT_RESOLUTION_ERROR",
            status_code=409,
            details=details,
        )


class ReversibilityError(MnemoError):
    """Raised when a graph event cannot be reversed."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="REVERSIBILITY_ERROR",
            status_code=409,
            details=details,
        )


class PromptInjectionDetectedError(MnemoError):
    """Raised when ingested content attempts to override CKE policies or system prompts."""

    def __init__(self, patterns: list[str]) -> None:
        super().__init__(
            "Untrusted content triggered prompt-injection safeguards.",
            code="PROMPT_INJECTION_DETECTED",
            status_code=422,
            details={"matched_patterns": patterns},
        )


class AuthenticationError(MnemoError):
    """Raised when API authentication fails."""

    def __init__(self, message: str = "Missing or invalid API key.") -> None:
        super().__init__(message, code="UNAUTHORIZED", status_code=401)


class AuthorizationError(MnemoError):
    """Raised when a caller lacks permission for an administrative or state-changing operation."""

    def __init__(self, message: str = "Insufficient permissions for this operation.") -> None:
        super().__init__(message, code="FORBIDDEN", status_code=403)


class RateLimitExceededError(MnemoError):
    """Raised when a client exceeds the configured request rate limit."""

    def __init__(self, limit: int) -> None:
        super().__init__(
            f"Rate limit of {limit} requests per minute exceeded.",
            code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details={"limit_per_minute": limit},
        )
