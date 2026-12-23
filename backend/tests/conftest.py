"""Shared pytest fixtures for MNEMO v2 backend tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.dependencies import ServiceContainer, build_container, reset_container
from app.main import create_app
from app.security import get_rate_limiter


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        mnemo_env="test",
        mnemo_storage_backend="memory",
        llm_provider="heuristic",
        embedding_backend="hash",
        mnemo_auth_enabled=False,
        mnemo_rate_limit_per_minute=1000,
    )


@pytest.fixture()
def container(test_settings: Settings) -> ServiceContainer:
    get_rate_limiter().reset()
    return build_container(test_settings)


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    get_rate_limiter().reset()
    reset_container(test_settings)
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
