"""Unit tests for model providers."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from nvidia_multi_agent_builder.models.providers.base import (
    CompletionRequest,
    CompletionResponse,
    Message,
    ModelProvider,
    ProviderError,
    ProviderErrorType,
)
from nvidia_multi_agent_builder.models.providers.nvidia import NVIDIAProvider
from nvidia_multi_agent_builder.models.providers.openai_compatible import OpenAICompatibleProvider
from nvidia_multi_agent_builder.models.providers.local import LocalProvider


class MockProvider(ModelProvider):
    """Mock provider for testing."""

    def __init__(self, name: str = "mock", should_fail: bool = False):
        super().__init__(name)
        self.should_fail = should_fail
        self.call_count = 0

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        self.call_count += 1
        if self.should_fail:
            raise ProviderError(
                message="Mock failure",
                error_type=ProviderErrorType.TRANSIENT,
                provider=self.name,
            )
        return CompletionResponse(
            content="Mock response",
            model=request.model,
            latency_ms=100.0,
        )

    async def stream_complete(self, request: CompletionRequest):
        yield CompletionResponse(content="Mock ", model=request.model, latency_ms=50.0)
        yield CompletionResponse(content="response", model=request.model, latency_ms=50.0)

    async def get_models(self):
        return []

    async def health_check(self):
        return not self.should_fail


class TestProviderError:
    """Test provider error classification."""

    def test_retryable_errors(self):
        """Test that transient errors are retryable."""
        error = ProviderError(
            message="timeout",
            error_type=ProviderErrorType.TIMEOUT,
            provider="test",
        )
        assert error.is_retryable() is True

    def test_non_retryable_errors(self):
        """Test that authentication errors are not retryable."""
        error = ProviderError(
            message="invalid api key",
            error_type=ProviderErrorType.AUTHENTICATION,
            provider="test",
        )
        assert error.is_retryable() is False

    def test_rate_limit_retryable(self):
        """Test rate limit is retryable."""
        error = ProviderError(
            message="rate limit",
            error_type=ProviderErrorType.RATE_LIMIT,
            provider="test",
        )
        assert error.is_retryable() is True


class TestCompletionRequest:
    """Test completion request."""

    def test_default_values(self):
        """Test default request values."""
        request = CompletionRequest(
            model="test-model",
            messages=[Message(role="user", content="Hello")],
        )
        assert request.temperature == 0.7
        assert request.max_tokens is None
        assert request.stream is False

    def test_custom_values(self):
        """Test custom request values."""
        request = CompletionRequest(
            model="test-model",
            messages=[Message(role="user", content="Hello")],
            temperature=0.5,
            max_tokens=100,
            stream=True,
        )
        assert request.temperature == 0.5
        assert request.max_tokens == 100
        assert request.stream is True


class TestMockProvider:
    """Test mock provider behavior."""

    @pytest.mark.asyncio
    async def test_complete_success(self):
        """Test successful completion."""
        provider = MockProvider("test")
        request = CompletionRequest(
            model="test-model",
            messages=[Message(role="user", content="Hello")],
        )

        response = await provider.complete(request)

        assert response.content == "Mock response"
        assert response.model == "test-model"
        assert provider.call_count == 1

    @pytest.mark.asyncio
    async def test_complete_failure(self):
        """Test failed completion."""
        provider = MockProvider("test", should_fail=True)
        request = CompletionRequest(
            model="test-model",
            messages=[Message(role="user", content="Hello")],
        )

        with pytest.raises(ProviderError) as exc_info:
            await provider.complete(request)

        assert exc_info.value.error_type == ProviderErrorType.TRANSIENT
        assert provider.call_count == 1

    @pytest.mark.asyncio
    async def test_stream_complete(self):
        """Test streaming completion."""
        provider = MockProvider("test")
        request = CompletionRequest(
            model="test-model",
            messages=[Message(role="user", content="Hello")],
            stream=True,
        )

        chunks = []
        async for chunk in provider.stream_complete(request):
            chunks.append(chunk)

        assert len(chunks) == 2
        assert chunks[0].content == "Mock "
        assert chunks[1].content == "response"


class TestNVIDIAProvider:
    """Test NVIDIA provider (mocked)."""

    @pytest.fixture
    def provider(self):
        return NVIDIAProvider(api_key="test-key")

    def test_known_models(self, provider):
        """Test known models are registered."""
        models = provider._available_models
        assert "nvidia/nemotron-3-ultra" in models
        assert "nvidia/llama-3.1-70b-instruct" in models

    def test_error_classification(self, provider):
        """Test error classification."""
        # Test rate limit
        error = provider.classify_error(Exception("rate limit exceeded"), 429)
        assert error.error_type == ProviderErrorType.RATE_LIMIT

        # Test authentication
        error = provider.classify_error(Exception("unauthorized"), 401)
        assert error.error_type == ProviderErrorType.AUTHENTICATION

        # Test timeout
        error = provider.classify_error(Exception("timeout"))
        assert error.error_type == ProviderErrorType.TIMEOUT


class TestOpenAICompatibleProvider:
    """Test OpenAI-compatible provider."""

    @pytest.fixture
    def provider(self):
        return OpenAICompatibleProvider(api_key="test-key")

    def test_common_models(self, provider):
        """Test common models are registered."""
        models = provider._available_models
        assert "gpt-4o" in models
        assert "gpt-3.5-turbo" in models
        assert "llama-3.1-70b-instruct" in models


class TestLocalProvider:
    """Test local provider."""

    @pytest.fixture
    def provider(self):
        return LocalProvider(endpoint_type="llamacpp")

    def test_default_models(self, provider):
        """Test default models are registered."""
        models = provider._available_models
        assert "llama-3.1-70b-instruct" in models
        assert "codellama-34b-instruct" in models

    def test_endpoint_types(self):
        """Test different endpoint types."""
        llamacpp = LocalProvider(endpoint_type="llamacpp")
        assert llamacpp._endpoint == "/v1/chat/completions"

        ollama = LocalProvider(endpoint_type="ollama")
        assert ollama._endpoint == "/api/chat"

        vllm = LocalProvider(endpoint_type="vllm")
        assert vllm._endpoint == "/v1/chat/completions"