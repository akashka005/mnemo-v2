"""Application configuration powered by Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Dict, List, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the MNEMO v2 backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    mnemo_env: Literal["development", "staging", "production", "test"] = "development"
    mnemo_api_version: str = "v1"
    mnemo_log_level: str = "INFO"
    app_name: str = "MNEMO v2 — Self-Evolving Cognitive Knowledge Engine"
    cors_origins: List[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"])

    # Graph / Storage
    mnemo_storage_backend: Literal["memory", "neo4j"] = "memory"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "mnemo_dev_password"
    neo4j_database: str = "neo4j"

    # LLM Provider (provider-agnostic by design; Groq is the default adapter)
    # Available Groq reasoning/text models: openai/gpt-oss-120b, openai/gpt-oss-20b, qwen/qwen3.8-27b
    llm_provider: Literal["groq", "heuristic"] = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1024
    llm_timeout_seconds: float = 30.0

    # Embeddings
    embedding_backend: Literal["sentence_transformers", "hash"] = "hash"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384

    # Security & Rate Limiting
    mnemo_auth_enabled: bool = False
    mnemo_api_keys: str = "dev-reader-key:reader,dev-admin-key:admin"
    mnemo_rate_limit_per_minute: int = 120

    # CKE Engine Thresholds
    cke_semantic_match_threshold: float = 0.72
    cke_supersede_evidence_margin: float = 0.18
    cke_min_authority_for_supersede: float = 0.65
    cke_high_conflict_severity: float = 0.60

    # Selective Forgetting Defaults
    forgetting_min_age_days: int = 90
    forgetting_low_confidence_threshold: float = 0.35
    forgetting_low_retrieval_threshold: int = 1

    def parsed_api_keys(self) -> Dict[str, str]:
        """Parse comma-separated `key:role` entries into a lookup dictionary."""
        mapping: Dict[str, str] = {}
        for item in self.mnemo_api_keys.split(","):
            entry = item.strip()
            if not entry:
                continue
            if ":" in entry:
                key, role = entry.split(":", 1)
                mapping[key.strip()] = role.strip().lower()
            else:
                mapping[entry] = "reader"
        return mapping


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
