"""Base abstractions for MNEMO v2 specialized agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class AgentTokenAccounting:
    """Tracks LLM token usage across a multi-agent workflow."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    def add(self, prompt_tokens: int, completion_tokens: int) -> None:
        self.prompt_tokens += prompt_tokens
        self.completion_tokens += completion_tokens

    def as_dict(self) -> Dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
        }


class BaseAgent:
    """Logical base class for specialized MNEMO agents."""

    agent_name: str = "base_agent"
