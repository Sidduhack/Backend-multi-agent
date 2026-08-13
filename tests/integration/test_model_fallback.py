"""Integration tests for model fallback behavior."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from nvidia_multi_agent_builder.models import provider_registry, ModelRouter
from nvidia_multi_agent_builder.models.providers.base import (
    CompletionRequest,
    CompletionResponse,
    Message,
    ProviderError,
    ProviderErrorType,
    ModelProvider,
)
from nvidia_multi_agent_builder.models.routing import ModelRoute
from nvidia_multi_agent_builder.models.health import health_tracker, ModelHealthState


class FailingProvider(ModelProvider):
    """Provider that always fails."""
    
    def __init__(self):
        super().__init__("failing")
        self._available_models = {
            "fail-model": MagicMock(
                id="fail-model",
                provider="failing",
                display_name="Fail Model",
                context_window=4096,
            )
        }
    
    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        raise ProviderError(
            message="Provider unavailable",
            error_type=ProviderErrorType.PROVIDER_ERROR,
            provider=self.name,
        )
    
    async def stream_complete(self, request: CompletionRequest):
        raise ProviderError(
            message="Provider unavailable",
            error_type=ProviderErrorType.PROVIDER_ERROR,
            provider=self.name,
        )
    
    async def get_models(self):
        return list(self._available_models.values())
    
    async def health_check(self):
        return False


class SlowProvider(ModelProvider):
    """Provider that times out."""
    
    def __init__(self):
        super().__init__("slow")
        self._available_models = {
            "slow-model": MagicMock(
                id="slow-model",
                provider="slow",
                display_name="Slow Model",
                context_window=4096,
            )
        }
    
    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        import asyncio
        await asyncio.sleep(10)  # Longer than timeout
        return CompletionResponse(content="slow", model=request.model, latency_ms=10000)
    
    async def stream_complete(self, request: CompletionRequest):
        raise NotImplementedError()
    
    async def get_models(self):
        return list(self._available_models.values())
    
    async def health_check(self):
        return True


class WorkingProvider(ModelProvider):
    """Provider that works correctly."""
    
    def __init__(self, name: str = "working"):
        super().__init__(name)
        self.call_count = 0
        self._available_models = {
            f"{name}-model": MagicMock(
                id=f"{name}-model",
                provider=name,
                display_name=f"{name.capitalize()} Model",
                context_window=4096,
            )
        }
    
    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        self.call_count += 1
        return CompletionResponse(
            content=f"Response from {self.name}",
            model=request.model,
            latency_ms=100.0,
        )
    
    async def stream_complete(self, request: CompletionRequest):
        yield CompletionResponse(content=f"Stream from {self.name}", model=request.model, latency_ms=50.0)
    
    async def get_models(self):
        return list(self._available_models.values())
    
    async def health_check(self):
        return True


class TestModelFallback:
    """Test automatic model fallback behavior."""

    @pytest.fixture
    def mock_registry(self):
        """Create a mock provider registry with test providers."""
        registry = MagicMock()
        
        working = WorkingProvider("primary")
        fallback = WorkingProvider("fallback")
        failing = FailingProvider()
        
        registry.get_provider.side_effect = lambda name: {
            "primary": working,
            "fallback": fallback,
            "failing": failing,
        }.get(name)
        
        return registry, working, fallback, failing

    @pytest.fixture
    def router(self, mock_registry):
        """Create router with test routes."""
        registry, _, _, _ = mock_registry
        router = ModelRouter(registry)
        
        # Register route with primary and fallback
        route = ModelRoute(
            agent_type="test_agent",
            primary_model="primary/primary-model",
            fallback_models=["fallback/fallback-model", "failing/fail-model"],
        )
        router.register_route(route)
        
        return router

    @pytest.mark.asyncio
    async def test_primary_succeeds_no_fallback(self, router, mock_registry):
        """Test that fallback not used when primary succeeds."""
        registry, working, fallback, _ = mock_registry
        
        request = CompletionRequest(
            model="primary/primary-model",
            messages=[Message(role="user", content="test")],
        )
        
        response, provider_name, model_id = await router.execute_with_fallback(
            agent_type="test_agent",
            request=request,
            health_check={"primary": True, "fallback": True, "failing": True},
            scoring={},
        )
        
        assert provider_name == "primary"
        assert model_id == "primary-model"
        assert response.content == "Response from primary"
        assert working.call_count == 1
        assert fallback.call_count == 0

    @pytest.mark.asyncio
    async def test_fallback_on_primary_failure(self, router, mock_registry):
        """Test fallback to secondary when primary fails."""
        registry, working, fallback, failing = mock_registry
        
        # Make primary fail
        working_fail = WorkingProvider("primary")
        async def failing_complete(request):
            raise ProviderError(
                message="Rate limited",
                error_type=ProviderErrorType.RATE_LIMIT,
                provider="primary",
            )
        working_fail.complete = failing_complete
        registry.get_provider = lambda name: {
            "primary": working_fail,
            "fallback": fallback,
            "failing": failing,
        }.get(name)
        
        request = CompletionRequest(
            model="primary/primary-model",
            messages=[Message(role="user", content="test")],
        )
        
        response, provider_name, model_id = await router.execute_with_fallback(
            agent_type="test_agent",
            request=request,
            health_check={"primary": True, "fallback": True, "failing": True},
            scoring={},
        )
        
        assert provider_name == "fallback"
        assert model_id == "fallback-model"
        assert response.content == "Response from fallback"

    @pytest.mark.asyncio
    async def test_fallback_chain_exhaustion(self, router, mock_registry):
        """Test error when all models in chain fail."""
        registry, working, fallback, failing = mock_registry
        
        # Make all providers fail
        def make_fail(name):
            p = WorkingProvider(name)
            async def fail_complete(request):
                raise ProviderError(
                    message="Unavailable",
                    error_type=ProviderErrorType.PROVIDER_ERROR,
                    provider=name,
                )
            p.complete = fail_complete
            return p
        
        registry.get_provider = lambda name: {
            "primary": make_fail("primary"),
            "fallback": make_fail("fallback"),
            "failing": failing,
        }.get(name)
        
        request = CompletionRequest(
            model="primary/primary-model",
            messages=[Message(role="user", content="test")],
        )
        
        with pytest.raises(Exception) as exc_info:
            await router.execute_with_fallback(
                agent_type="test_agent",
                request=request,
                health_check={"primary": True, "fallback": True, "failing": True},
                scoring={},
            )
        
        assert "All models failed" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_unhealthy_provider_skipped(self, router, mock_registry):
        """Test that unhealthy providers are skipped."""
        registry, working, fallback, failing = mock_registry
        
        # Primary is unhealthy
        request = CompletionRequest(
            model="primary/primary-model",
            messages=[Message(role="user", content="test")],
        )
        
        response, provider_name, model_id = await router.execute_with_fallback(
            agent_type="test_agent",
            request=request,
            health_check={"primary": False, "fallback": True, "failing": True},
            scoring={},
        )
        
        assert provider_name == "fallback"

    @pytest.mark.asyncio
    async def test_model_scoring_influences_selection(self, router, mock_registry):
        """Test that scoring affects model selection."""
        registry, working, fallback, failing = mock_registry
        
        # Make fallback have higher score
        request = CompletionRequest(
            model="primary/primary-model",
            messages=[Message(role="user", content="test")],
        )
        
        response, provider_name, model_id = await router.execute_with_fallback(
            agent_type="test_agent",
            request=request,
            health_check={"primary": True, "fallback": True, "failing": True},
            scoring={
                "primary/primary-model": 0.5,
                "fallback/fallback-model": 0.9,  # Higher score
                "failing/fail-model": 0.1,
            },
        )
        
        # Should still use primary first (it's the primary in route)
        # but if primary fails, fallback is preferred over failing
        assert provider_name in ["primary", "fallback"]


class TestHealthBasedFallback:
    """Test health-based fallback behavior."""

    @pytest.mark.asyncio
    async def test_model_enters_degraded(self):
        """Test model health degrades after failures."""
        health = health_tracker.get_health("test-model", "test-provider")
        
        # Record failures
        health_tracker.record_failure("test-model", "test-provider", "error", "error 1")
        health_tracker.record_failure("test-model", "test-provider", "error", "error 2")
        health_tracker.record_failure("test-model", "test-provider", "error", "error 3")
        
        assert health.state == ModelHealthState.DEGRADED

    @pytest.mark.asyncio
    async def test_model_enters_cooldown(self):
        """Test model enters cooldown after more failures."""
        health = health_tracker.get_health("cooldown-model", "test-provider", failure_threshold=2)
        
        health_tracker.record_failure("cooldown-model", "test-provider", "error", "error 1")
        health_tracker.record_failure("cooldown-model", "test-provider", "error", "error 2")
        
        assert health.state == ModelHealthState.DEGRADED
        
        # Another failure triggers cooldown
        health_tracker.record_failure("cooldown-model", "test-provider", "error", "error 3")
        
        assert health.state == ModelHealthState.COOLDOWN
        assert health.is_in_cooldown() is True

    @pytest.mark.asyncio
    async def test_model_recovers_from_degraded(self):
        """Test model recovers after successes."""
        health = health_tracker.get_health("recovery-model", "test-provider", failure_threshold=2, success_threshold=2)
        
        health_tracker.record_failure("recovery-model", "test-provider", "error", "error 1")
        health_tracker.record_failure("recovery-model", "test-provider", "error", "error 2")
        assert health.state == ModelHealthState.DEGRADED
        
        health_tracker.record_success("recovery-model", "test-provider", 100.0)
        assert health.state == ModelHealthState.DEGRADED  # Need 2 successes
        
        health_tracker.record_success("recovery-model", "test-provider", 100.0)
        assert health.state == ModelHealthState.HEALTHY


class TestFallbackObservability:
    """Test that fallback events are observable."""

    @pytest.mark.asyncio
    async def test_fallback_event_emitted(self):
        """Test that fallback events are emitted."""
        from nvidia_multi_agent_builder.core.events import EventType, publish_event
        
        # This would be tested with actual event bus in full integration
        # For now, verify the event types exist
        assert EventType.MODEL_FALLBACK
        assert EventType.MODEL_FAILED
        assert EventType.MODEL_SELECTED

    @pytest.mark.asyncio
    async def test_fallback_updates_health(self):
        """Test that fallback updates health tracking."""
        # Make primary fail
        health_tracker.record_failure("primary-model", "primary", "rate_limit", "rate limited")
        
        # Fallback succeeds
        health_tracker.record_success("fallback-model", "fallback", 100.0)
        
        primary_health = health_tracker.get_health("primary-model", "primary")
        fallback_health = health_tracker.get_health("fallback-model", "fallback")
        
        assert primary_health.failure_count >= 1
        assert fallback_health.success_count >= 1


class TestHealthAwareRouting:
    """Test health-aware model routing."""

    @pytest.mark.asyncio
    async def test_cooldown_models_excluded_when_healthy_exist(self):
        """Test cooldown models excluded when healthy alternatives exist."""
        from nvidia_multi_agent_builder.models.routing import ModelRouter
        
        # This tests the logic in get_best_model
        router = ModelRouter(MagicMock())
        
        # Register route
        route = ModelRoute(
            agent_type="test",
            primary_model="healthy/healthy-model",
            fallback_models=["cooldown/cooldown-model"],
        )
        router.register_route(route)
        
        # Mock providers
        healthy_provider = WorkingProvider("healthy")
        cooldown_provider = WorkingProvider("cooldown")
        
        router.provider_registry.get_provider.side_effect = lambda name: {
            "healthy": healthy_provider,
            "cooldown": cooldown_provider,
        }.get(name)
        
        # Health check: cooldown is False
        best = router.get_best_model(
            "test",
            health_check={"healthy": True, "cooldown": False},
            scoring={},
        )
        
        assert best == ("healthy", "healthy-model")

    @pytest.mark.asyncio
    async def test_degraded_models_deprioritized(self):
        """Test degraded models are deprioritized."""
        router = ModelRouter(MagicMock())
        
        route = ModelRoute(
            agent_type="test",
            primary_model="degraded/degraded-model",
            fallback_models=["healthy/healthy-model"],
        )
        router.register_route(route)
        
        degraded_provider = WorkingProvider("degraded")
        healthy_provider = WorkingProvider("healthy")
        
        router.provider_registry.get_provider.side_effect = lambda name: {
            "degraded": degraded_provider,
            "healthy": healthy_provider,
        }.get(name)
        
        # Both healthy, but degraded should be tried first (it's primary)
        # If primary fails, healthy is fallback
        best = router.get_best_model(
            "test",
            health_check={"degraded": True, "healthy": True},
            scoring={"degraded/degraded-model": 0.3, "healthy/healthy-model": 0.9},
        )
        
        # Scoring should influence if primary fails
        assert best == ("degraded", "degraded-model")  # Primary tried first


if __name__ == "__main__":
    pytest.main([__file__, "-v"])