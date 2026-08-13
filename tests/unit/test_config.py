"""Unit tests for configuration."""

import pytest

from nvidia_multi_agent_builder.config.settings import Settings


class TestSettings:
    """Test settings configuration."""

    def test_default_settings(self):
        """Test default settings values."""
        settings = Settings(
            environment="testing",
            nvidia_api_key="test-key",
        )

        assert settings.app_name == "NVIDIA Multi-Agent Builder"
        assert settings.environment == "testing"
        assert settings.api_port == 8000
        assert settings.database_url == "sqlite+aiosqlite:///./data/app.db"

    def test_settings_validation_missing_keys(self):
        """Test validation when no API keys provided."""
        settings = Settings(
            environment="testing",
            nvidia_api_key=None,
            openai_api_key=None,
        )

        errors = settings.validate_providers()
        assert len(errors) == 1
        assert "At least one model provider API key required" in errors[0]

    def test_settings_validation_with_nvidia_key(self):
        """Test validation with NVIDIA key."""
        settings = Settings(
            environment="testing",
            nvidia_api_key="test-key",
        )

        errors = settings.validate_providers()
        assert len(errors) == 0

    def test_settings_validation_with_openai_key(self):
        """Test validation with OpenAI key."""
        settings = Settings(
            environment="testing",
            openai_api_key="test-key",
        )

        errors = settings.validate_providers()
        assert len(errors) == 0