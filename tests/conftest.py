"""Pytest configuration and fixtures."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from nvidia_multi_agent_builder.config.settings import Settings
from nvidia_multi_agent_builder.db.base import Base
from nvidia_multi_agent_builder.db.session import get_session


# Test settings
@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(
        environment="testing",
        debug=True,
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/1",
        nvidia_api_key="test-key",
        log_level="DEBUG",
        log_format="console",
    )


# Event loop
@pytest.fixture(scope="session")
def event_loop() -> asyncio.AbstractEventLoop:
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# Database
@pytest.fixture(scope="function")
async def db_engine(test_settings: Settings):
    from nvidia_multi_agent_builder.db.base import init_engine
    import sqlalchemy.pool as pool
    init_engine(
        test_settings.database_url,
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
        echo=test_settings.database_echo,
    )
    from nvidia_multi_agent_builder.db.base import engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture(scope="function")
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    async_session = async_sessionmaker(db_engine, expire_on_commit=False, class_=AsyncSession)
    async with async_session() as session:
        yield session


# Mock providers
@pytest.fixture
def mock_nvidia_provider():
    provider = AsyncMock()
    provider.complete.return_value = "Mock response"
    provider.health_check.return_value = True
    provider.get_models.return_value = []
    return provider


@pytest.fixture
def mock_openai_provider():
    provider = AsyncMock()
    provider.complete.return_value = "Mock response"
    provider.health_check.return_value = True
    provider.get_models.return_value = []
    return provider


# FastAPI test client
@pytest.fixture
def test_client(test_settings: Settings, db_session: AsyncSession):
    from fastapi.testclient import TestClient
    from nvidia_multi_agent_builder.api.main import create_app

    app = create_app(test_settings)

    # Override dependency
    async def override_get_session():
        yield db_session

    app.dependency_overrides[get_session] = override_get_session

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


# Sample data fixtures
@pytest.fixture
def sample_project_data() -> dict[str, Any]:
    return {
        "name": "Test Project",
        "description": "A test project for unit tests",
        "requirements": {
            "type": "web_app",
            "features": ["auth", "api", "dashboard"],
        },
    }


@pytest.fixture
def sample_task_data() -> dict[str, Any]:
    return {
        "description": "Implement user authentication",
        "priority": "high",
        "input_data": {"framework": "fastapi", "auth_type": "jwt"},
    }


# Async test helper
@pytest.fixture
def async_client():
    """Create an async test client."""
    from httpx import ASGITransport, AsyncClient
    from nvidia_multi_agent_builder.api.main import create_app
    from nvidia_multi_agent_builder.config.settings import Settings

    test_settings = Settings(
        environment="testing",
        database_url="sqlite+aiosqlite:///:memory:",
        nvidia_api_key="test-key",
    )
    app = create_app(test_settings)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# Markers
def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "slow: Slow tests")
    config.addinivalue_line("markers", "benchmark: Performance benchmarks")