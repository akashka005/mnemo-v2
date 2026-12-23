"""Groq API LLM adapter with graceful deterministic fallback."""

from __future__ import annotations

import logging
from typing import Optional

from app.config import Settings
from app.llm.base import LLMProvider, LLMResponse

logger = logging.getLogger(__name__)


class GroqLLMClient(LLMProvider):
    """Inference adapter backed by Groq API, falling back cleanly when unconfigured."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None
        if settings.llm_provider == "groq" and settings.groq_api_key:
            try:
                from groq import Groq

                self._client = Groq(
                    api_key=settings.groq_api_key,
                    timeout=settings.llm_timeout_seconds,
                )
            except Exception as exc:  # pragma: no cover - depends on external SDK/network
                logger.warning("Failed to initialize Groq client; falling back to heuristic mode: %s", exc)
                self._client = None

    @property
    def provider_name(self) -> str:
        return "groq" if self._client is not None else "heuristic"

    @property
    def is_available(self) -> bool:
        return self._client is not None

    def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        if self._client is None:
            return LLMResponse(
                content="",
                model="heuristic-fallback",
                prompt_tokens=0,
                completion_tokens=0,
                used_fallback=True,
            )

        kwargs = {
            "model": self._settings.groq_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature if temperature is not None else self._settings.llm_temperature,
            "max_tokens": max_tokens if max_tokens is not None else self._settings.llm_max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:  # pragma: no cover - live network call
            resp = self._client.chat.completions.create(**kwargs)
            content = resp.choices[0].message.content or ""
            usage = getattr(resp, "usage", None)
            return LLMResponse(
                content=content,
                model=self._settings.groq_model,
                prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
                used_fallback=False,
            )
        except Exception as exc:  # pragma: no cover - live network call
            logger.warning("Groq inference call failed; using deterministic fallback: %s", exc)
            return LLMResponse(
                content="",
                model="heuristic-fallback",
                prompt_tokens=0,
                completion_tokens=0,
                used_fallback=True,
            )
