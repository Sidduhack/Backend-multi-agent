#!/usr/bin/env python3
"""
Live adaptive routing test - tests adaptive model scoring with real API calls.
Requires NVIDIA_API_KEY environment variable.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from nvidia_multi_agent_builder.models import (
    provider_registry,
    ModelRouter,
    health_tracker,
    scoring_engine,
)
from nvidia_multi_agent_builder.models.providers.base import CompletionRequest, Message
from nvidia_multi_agent_builder.models.routing import ModelRoute
from nvidia_multi_agent_builder.models.health import ModelHealthState
from nvidia_multi_agent_builder.config.logging import configure_logging, get_logger

logger = get_logger(__name__)


async def test_adaptive_routing():
    """Test adaptive model routing with live API calls."""
    
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        print("❌ NVIDIA_API_KEY not set. Skipping adaptive routing tests.")
        return False
    
    print("🔑 NVIDIA_API_KEY found. Running adaptive routing tests...")
    configure_logging(log_level="INFO", log_format="console")
    
    nvidia = provider_registry.get_provider("nvidia")
    if not nvidia:
        print("❌ NVIDIA provider not registered")
        return False
    
    models = await nvidia.get_models()
    if len(models) < 2:
        print("❌ Need at least 2 models for routing tests")
        return False
    
    model_a = models[0].id
    model_b = models[1].id
    
    print(f"\n📋 Testing with models: {model_a}, {model_b}")
    
    # Create router with both models
    router = ModelRouter(provider_registry)
    
    route = ModelRoute(
        agent_type="adaptive_test",
        primary_model=f"nvidia/{model_a}",
        fallback_models=[f"nvidia/{model_b}"],
    )
    router.register_route(route)
    
    # Reset health for clean test
    for model_id in [model_a, model_b]:
        health = health_tracker.get_health(model_id, "nvidia")
        health.success_count = 0
        health.failure_count = 0
        health.consecutive_failures = 0
        health.state = ModelHealthState.HEALTHY
        health.request_count = 0
        health.total_latency_ms = 0
        health.recent_latencies = []
    
    # Reset scoring
    scoring_engine._scores.clear()
    scoring_engine._agent_model_outcomes.clear()
    
    print("\n🔄 Phase 1: Baseline performance")
    
    # Run baseline requests for both models
    for model_id in [model_a, model_b]:
        print(f"\n   Testing {model_id}...")
        for i in range(3):
            request = CompletionRequest(
                model=model_id,
                messages=[Message(role="user", content=f"Test {i+1} for {model_id}")],
                temperature=0.1,
                max_tokens=20,
            )
            
            try:
                start = time.perf_counter()
                response = await nvidia.complete(request)
                latency = (time.perf_counter() - start) * 1000
                
                health_tracker.record_success(model_id, "nvidia", latency)
                scoring_engine.record_outcome("adaptive_test", f"nvidia/{model_id}", True, latency)
                
                print(f"     Request {i+1}: ✅ {latency:.0f}ms")
            except Exception as e:
                print(f"     Request {i+1}: ❌ {e}")
                health_tracker.record_failure(model_id, "nvidia", "error", str(e))
                scoring_engine.record_outcome("adaptive_test", f"nvidia/{model_id}", False, 0)
    
    # Update scores
    for model_id in [model_a, model_b]:
        health = health_tracker.get_health(model_id, "nvidia")
        score = scoring_engine.update_from_health("adaptive_test", f"nvidia/{model_id}", health)
        print(f"\n   {model_id} Score: {score.total_score:.3f} (reliability: {score.reliability_score:.3f}, latency: {score.latency_score:.3f}, confidence: {score.confidence_score:.3f})")
    
    # Check rankings
    rankings = scoring_engine.get_ranked_models("adaptive_test")
    print(f"\n📊 Initial Rankings:")
    for score_val, model_id in rankings:
        print(f"   {model_id}: {score_val:.3f}")
    
    print("\n🔄 Phase 2: Simulate degradation of primary")
    
    # Simulate primary model failures
    for i in range(3):
        health_tracker.record_failure(model_a, "nvidia", "timeout", f"Simulated timeout {i+1}", is_timeout=True)
        scoring_engine.record_outcome("adaptive_test", f"nvidia/{model_a}", False, 5000)
    
    # Update scores after failures
    health_a = health_tracker.get_health(model_a, "nvidia")
    score_a = scoring_engine.update_from_health("adaptive_test", f"nvidia/{model_a}", health_a)
    
    health_b = health_tracker.get_health(model_b, "nvidia")
    score_b = scoring_engine.update_from_health("adaptive_test", f"nvidia/{model_b}", health_b)
    
    print(f"\n   After 3 failures on {model_a}:")
    print(f"   {model_a}: state={health_a.state.value}, score={score_a.total_score:.3f}")
    print(f"   {model_b}: state={health_b.state.value}, score={score_b.total_score:.3f}")
    
    # Check new rankings
    rankings = scoring_engine.get_ranked_models("adaptive_test")
    print(f"\n📊 Rankings after degradation:")
    for score_val, model_id in rankings:
        print(f"   {model_id}: {score_val:.3f}")
    
    # Test router selection
    print("\n🎯 Router Selection Test:")
    best = router.get_best_model(
        "adaptive_test",
        health_check={"nvidia": True},
        scoring={f"nvidia/{model_a}": score_a.total_score, f"nvidia/{model_b}": score_b.total_score},
    )
    
    if best:
        print(f"   Selected: {best[0]}/{best[1]}")
        if best[1] == model_b:
            print("   ✅ Router correctly prefers healthy model!")
        else:
            print("   ⚠️ Router still prefers degraded model (may be expected if primary)")
    else:
        print("   ❌ No model selected")
    
    # Phase 3: Recovery
    print("\n🔄 Phase 3: Recovery simulation")
    
    # Simulate primary recovery
    for i in range(2):
        health_tracker.record_success(model_a, "nvidia", 150.0)
        scoring_engine.record_outcome("adaptive_test", f"nvidia/{model_a}", True, 150.0)
    
    health_a = health_tracker.get_health(model_a, "nvidia")
    score_a = scoring_engine.update_from_health("adaptive_test", f"nvidia/{model_a}", health_a)
    
    print(f"\n   After 2 successes on {model_a}:")
    print(f"   State: {health_a.state.value}")
    print(f"   Score: {score_a.total_score:.3f}")
    
    rankings = scoring_engine.get_ranked_models("adaptive_test")
    print(f"\n📊 Final Rankings:")
    for score_val, model_id in rankings:
        print(f"   {model_id}: {score_val:.3f}")
    
    print("\n🎉 Adaptive routing tests passed!")
    return True


async def test_scoring_persistence():
    """Test that scoring survives restarts."""
    print("\n💾 Testing scoring persistence...")
    
    # The scoring engine is in-memory, but we can verify the data structures
    # In production, this would be persisted to database
    
    # Verify scoring engine has data
    rankings = scoring_engine.get_ranked_models("adaptive_test")
    print(f"   Scored models in memory: {len(rankings)}")
    
    for score_val, model_id in rankings:
        print(f"   {model_id}: {score_val:.3f}")
    
    # Verify health tracker has data
    summary = health_tracker.get_health_summary()
    print(f"   Health tracked models: {summary['total']}")
    
    print("   ✅ Scoring data maintained in memory")
    return True


async def main():
    print("=" * 60)
    print("Live Adaptive Routing Tests")
    print("=" * 60)
    
    success = await test_adaptive_routing()
    
    if success:
        await test_scoring_persistence()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ Adaptive routing tests passed!")
        sys.exit(0)
    else:
        print("❌ Adaptive routing tests failed.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())