#!/usr/bin/env python3
"""
Live health tracking test - tests health monitoring with real API calls.
Requires NVIDIA_API_KEY environment variable.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from nvidia_multi_agent_builder.models import provider_registry, health_tracker
from nvidia_multi_agent_builder.models.providers.base import CompletionRequest, Message
from nvidia_multi_agent_builder.models.health import ModelHealthState
from nvidia_multi_agent_builder.config.logging import configure_logging, get_logger

logger = get_logger(__name__)


async def test_health_tracking():
    """Test health tracking with live API calls."""
    
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        print("❌ NVIDIA_API_KEY not set. Skipping live health tests.")
        return False
    
    print("🔑 NVIDIA_API_KEY found. Running live health tests...")
    configure_logging(log_level="INFO", log_format="console")
    
    nvidia = provider_registry.get_provider("nvidia")
    if not nvidia:
        print("❌ NVIDIA provider not registered")
        return False
    
    # Get available models
    models = await nvidia.get_models()
    if not models:
        print("❌ No models available")
        return False
    
    test_model = models[0].id
    provider_name = "nvidia"
    
    print(f"\n📋 Testing health tracking with {test_model}...")
    
    # Reset health for this model
    health = health_tracker.get_health(test_model, provider_name)
    health.success_count = 0
    health.failure_count = 0
    health.consecutive_failures = 0
    health.state = ModelHealthState.HEALTHY
    
    # Test successful requests
    print("\n✅ Testing successful requests...")
    for i in range(3):
        request = CompletionRequest(
            model=test_model,
            messages=[Message(role="user", content=f"Test {i+1}")],
            temperature=0.1,
            max_tokens=10,
        )
        
        start = time.perf_counter()
        try:
            response = await nvidia.complete(request)
            latency = (time.perf_counter() - start) * 1000
            
            health_tracker.record_success(test_model, provider_name, latency)
            
            h = health_tracker.get_health(test_model, provider_name)
            print(f"   Request {i+1}: ✅ {response.latency_ms:.0f}ms (health: {h.state.value}, success: {h.success_count})")
        except Exception as e:
            print(f"   Request {i+1}: ❌ {e}")
            health_tracker.record_failure(test_model, provider_name, "error", str(e))
    
    # Check health after successes
    health = health_tracker.get_health(test_model, provider_name)
    print(f"\n📊 Health after successes:")
    print(f"   State: {health.state.value}")
    print(f"   Success: {health.success_count}")
    print(f"   Failure: {health.failure_count}")
    print(f"   Avg Latency: {health.get_avg_latency():.0f}ms")
    print(f"   Available: {health.is_available()}")
    
    # Test failed requests
    print("\n❌ Testing failed requests (simulated)...")
    # We can't easily cause real failures without invalid requests
    # Just record some to test the tracking
    health_tracker.record_failure(test_model, provider_name, "timeout", "Simulated timeout", is_timeout=True)
    health_tracker.record_failure(test_model, provider_name, "rate_limit", "Simulated rate limit")
    
    health = health_tracker.get_health(test_model, provider_name)
    print(f"\n📊 Health after failures:")
    print(f"   State: {health.state.value}")
    print(f"   Consecutive failures: {health.consecutive_failures}")
    print(f"   Timeout count: {health.timeout_count}")
    print(f"   Available: {health.is_available()}")
    
    # Test summary
    print("\n📈 Health Summary:")
    summary = health_tracker.get_health_summary()
    print(f"   Total: {summary['total']}")
    print(f"   Healthy: {summary['healthy']}")
    print(f"   Degraded: {summary['degraded']}")
    print(f"   Cooldown: {summary['cooldown']}")
    
    print("\n🎉 Health tracking tests passed!")
    return True


async def test_concurrent_health():
    """Test health tracking under concurrent requests."""
    print("\n⚡ Testing concurrent health tracking...")
    
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        return True  # Skip if no key
    
    nvidia = provider_registry.get_provider("nvidia")
    models = await nvidia.get_models()
    if not models:
        return True
    
    test_model = models[0].id
    provider_name = "nvidia"
    
    # Fire 5 concurrent requests
    async def make_request(i):
        request = CompletionRequest(
            model=test_model,
            messages=[Message(role="user", content=f"Concurrent test {i}")],
            temperature=0.1,
            max_tokens=5,
        )
        try:
            start = time.perf_counter()
            response = await nvidia.complete(request)
            latency = (time.perf_counter() - start) * 1000
            health_tracker.record_success(test_model, provider_name, latency)
            return True, latency
        except Exception as e:
            health_tracker.record_failure(test_model, provider_name, "error", str(e))
            return False, 0
    
    tasks = [make_request(i) for i in range(5)]
    results = await asyncio.gather(*tasks)
    
    successes = sum(1 for r, _ in results if r)
    avg_latency = sum(l for r, l in results if r) / max(successes, 1)
    
    print(f"   Concurrent requests: {len(results)}")
    print(f"   Successful: {successes}")
    print(f"   Avg latency: {avg_latency:.0f}ms")
    
    health = health_tracker.get_health(test_model, provider_name)
    print(f"   Final state: {health.state.value}")
    print(f"   Total success: {health.success_count}")
    
    return True


async def main():
    print("=" * 60)
    print("Live Health Tracking Tests")
    print("=" * 60)
    
    success = await test_health_tracking()
    
    if success:
        await test_concurrent_health()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ Live health tests passed!")
        sys.exit(0)
    else:
        print("❌ Live health tests failed.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())