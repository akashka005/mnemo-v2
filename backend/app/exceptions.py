from __future__ import annotations
from typing import Any, Dict, Optional

class MnemoError(Exception):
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
    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            f"{resource} '{identifier}' was not found.",
            code="NOT_FOUND",
            status_code=404,
            details={"resource": resource, "id": identifier},
        )


class ConflictResolutionError(MnemoError):

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="CONFLICT_RESOLUTION_ERROR",
            status_code=409,
            details=details,
        )


class ReversibilityError(MnemoError):

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message,
            code="REVERSIBILITY_ERROR",
            status_code=409,
            details=details,
        )


class PromptInjectionDetectedError(MnemoError):

    def __init__(self, patterns: list[str]) -> None:
        super().__init__(
            "Untrusted content triggered prompt-injection safeguards.",
            code="PROMPT_INJECTION_DETECTED",
            status_code=422,
            details={"matched_patterns": patterns},
        )


class AuthenticationError(MnemoError):

    def __init__(self, message: str = "Missing or invalid API key.") -> None:
        super().__init__(message, code="UNAUTHORIZED", status_code=401)


class AuthorizationError(MnemoError):

    def __init__(self, message: str = "Insufficient permissions for this operation.") -> None:
        super().__init__(message, code="FORBIDDEN", status_code=403)


class RateLimitExceededError(MnemoError):

    def __init__(self, limit: int) -> None:
        super().__init__(
            f"Rate limit of {limit} requests per minute exceeded.",
            code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details={"limit_per_minute": limit},
        )
