#!/usr/bin/env python3
"""
Live fallback test - tests actual model fallback behavior.
Requires NVIDIA_API_KEY environment variable.
"""

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from nvidia_multi_agent_builder.models import provider_registry, ModelRouter
from nvidia_multi_agent_builder.models.providers.base import CompletionRequest, Message
from nvidia_multi_agent_builder.models.routing import ModelRoute
from nvidia_multi_agent_builder.models.health import health_tracker
from nvidia_multi_agent_builder.config.logging import configure_logging, get_logger

logger = get_logger(__name__)


async def test_live_fallback():
    """Test fallback with real providers."""
    
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        print("❌ NVIDIA_API_KEY not set. Skipping live fallback tests.")
        return False
    
    print("🔑 NVIDIA_API_KEY found. Running live fallback tests...")
    configure_logging(log_level="INFO", log_format="console")
    
    # Create registry with NVIDIA provider
    nvidia = provider_registry.get_provider("nvidia")
    if not nvidia:
        print("❌ NVIDIA provider not registered")
        return False
    
    # Create router with NVIDIA as primary and a failing fallback
    router = ModelRouter(provider_registry)
    
    route = ModelRoute(
        agent_type="live_test",
        primary_model="nvidia/nemotron-3-ultra",
        fallback_models=["nvidia/llama-3.1-70b-instruct"],  # Different model as fallback
    )
    router.register_route(route)
    
    print("\n📋 Testing primary model...")
    request = CompletionRequest(
        model="nvidia/nemotron-3-ultra",
        messages=[Message(role="user", content="Reply with just 'OK'")],
        temperature=0.1,
        max_tokens=10,
    )
    
    try:
        response, provider_name, model_id = await router.execute_with_fallback(
            agent_type="live_test",
            request=request,
            health_check={"nvidia": True},
            scoring={},
        )
        print(f"   ✅ Primary succeeded: {provider_name}/{model_id}")
        print(f"   Latency: {response.latency_ms:.0f}ms")
        
        # Record success for health tracking
        health_tracker.record_success(model_id, provider_name, response.latency_ms)
        
    except Exception as e:
        print(f"   ❌ Primary failed: {e}")
        return False
    
    # Test with invalid model to trigger fallback
    print("\n🔄 Testing fallback with invalid primary...")
    route_invalid = ModelRoute(
        agent_type="live_test_fallback",
        primary_model="nvidia/invalid-model-that-does-not-exist",
        fallback_models=["nvidia/nemotron-3-ultra"],
    )
    router.register_route(route_invalid)
    
    request2 = CompletionRequest(
        model="nvidia/invalid-model-that-does-not-exist",
        messages=[Message(role="user", content="Reply with just 'OK'")],
        temperature=0.1,
        max_tokens=10,
    )
    
    try:
        response, provider_name, model_id = await router.execute_with_fallback(
            agent_type="live_test_fallback",
            request=request2,
            health_check={"nvidia": True},
            scoring={},
        )
        print(f"   ✅ Fallback succeeded: {provider_name}/{model_id}")
        print(f"   Latency: {response.latency_ms:.0f}ms")
        
        health_tracker.record_success(model_id, provider_name, response.latency_ms)
        
    except Exception as e:
        print(f"   ❌ Fallback failed: {e}")
        return False
    
    # Check health summary
    print("\n📊 Health Summary:")
    summary = health_tracker.get_health_summary()
    print(f"   Total models: {summary['total']}")
    print(f"   Healthy: {summary['healthy']}")
    print(f"   Degraded: {summary['degraded']}")
    print(f"   Cooldown: {summary['cooldown']}")
    
    print("\n🎉 Live fallback tests passed!")
    return True


async def test_rate_limit_handling():
    """Test rate limit handling (simulated)."""
    print("\n🚦 Testing rate limit handling...")
    # This would require actual rate limiting which we can't easily test
    # Just verify the error classification works
    from nvidia_multi_agent_builder.models.providers.nvidia import NVIDIAProvider
    from nvidia_multi_agent_builder.models.providers.base import ProviderErrorType
    
    provider = NVIDIAProvider(api_key=os.getenv("NVIDIA_API_KEY", "test"))
    
    # Test error classification
    error_429 = Exception("Rate limit exceeded")
    classified = provider.classify_error(error_429, 429)
    assert classified.error_type == ProviderErrorType.RATE_LIMIT
    print("   ✅ Rate limit classification works")
    
    error_401 = Exception("Unauthorized")
    classified = provider.classify_error(error_401, 401)
    assert classified.error_type == ProviderErrorType.AUTHENTICATION
    print("   ✅ Auth error classification works")


async def main():
    print("=" * 60)
    print("Live Fallback Tests")
    print("=" * 60)
    
    success = await test_live_fallback()
    
    if success:
        await test_rate_limit_handling()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ Live fallback tests passed!")
        sys.exit(0)
    else:
        print("❌ Live fallback tests failed.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())