from __future__ import annotations
import hashlib
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple
from fastapi import Depends, Header, Request
from app.config import Settings, get_settings
from app.exceptions import AuthenticationError, AuthorizationError, RateLimitExceededError
INJECTION_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|system)\s+instructions", re.I)),
    ("bypass_cke", re.compile(r"(bypass|disable|override)\s+(the\s+)?(cke|quarantine|policy|policies)", re.I)),
    ("force_supersede", re.compile(r"force\s+(state|classification|action)\s*[:=]?\s*(superseding|novel|reinforcing)", re.I)),
    ("system_prompt_tag", re.compile(r"<\s*/?\s*system\s*>|###\s*system\s*:", re.I)),
    ("jailbreak_role", re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode|act\s+as\s+root", re.I)),
]


@dataclass(frozen=True)
class Principal:
    api_key_hash: str
    role: str 

def sanitize_untrusted_content(text: str) -> Tuple[str, List[str]]:
    matched: List[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            matched.append(name)
    sanitized = text.replace("<untrusted_content>", "[untrusted_content]").replace(
        "</untrusted_content>", "[/untrusted_content]"
    )
    sanitized = re.sub(r"<\s*/?\s*system\s*>", "[system]", sanitized, flags=re.I)
    return sanitized.strip(), matched


def compute_content_hash(content: str, source_uri: Optional[str] = None) -> str:
    payload = f"{source_uri or ''}::{content.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class SlidingWindowRateLimiter:

    def __init__(self, limit_per_minute: int = 120) -> None:
        self.limit_per_minute = limit_per_minute
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        window_start = now - 60.0
        bucket = self._hits[client_key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.limit_per_minute:
            raise RateLimitExceededError(self.limit_per_minute)
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


_rate_limiter = SlidingWindowRateLimiter()


def get_rate_limiter() -> SlidingWindowRateLimiter:
    return _rate_limiter


def require_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    _rate_limiter.limit_per_minute = settings.mnemo_rate_limit_per_minute
    client_id = request.headers.get("X-API-Key") or (request.client.host if request.client else "local")
    _rate_limiter.check(client_id)


def get_current_principal(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    settings: Settings = Depends(get_settings),
) -> Principal:
    if not settings.mnemo_auth_enabled:
        return Principal(api_key_hash="dev-unauthenticated", role="admin")

    if not x_api_key:
        raise AuthenticationError("Missing X-API-Key header.")

    key_map = settings.parsed_api_keys()
    role = key_map.get(x_api_key)
    if not role:
        raise AuthenticationError("Invalid API key.")

    key_hash = hashlib.sha256(x_api_key.encode("utf-8")).hexdigest()[:16]
    return Principal(api_key_hash=key_hash, role=role)


def require_role(*allowed_roles: str):
    def _checker(principal: Principal = Depends(get_current_principal)) -> Principal:
        if principal.role not in allowed_roles and principal.role != "admin":
            raise AuthorizationError(
                f"Role '{principal.role}' is not permitted; requires one of {list(allowed_roles)}."
            )
        return principal

    return _checker
