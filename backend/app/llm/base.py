"""Provider-agnostic LLM interface (v2.md Section 10).

Keeps the CKE engine and agent pipeline decoupled from any specific LLM vendor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class LLMResponse:
    """Normalized LLM generation output with token usage tracking."""

    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    used_fallback: bool = False
    raw: Optional[Dict] = field(default=None)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMProvider(ABC):
    """Abstract base class for inference adapters (Groq, OpenAI, local Ollama, etc.)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the adapter identifier."""

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Return True if live remote/local inference is configured."""

    @abstractmethod
    def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Generate a completion for the given system and user prompts."""
