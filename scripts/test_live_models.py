#!/usr/bin/env python3
"""
Live model test script - tests actual NVIDIA API models.
Requires NVIDIA_API_KEY environment variable.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from nvidia_multi_agent_builder.models.providers import provider_registry
from nvidia_multi_agent_builder.models.providers.nvidia import NVIDIAProvider
from nvidia_multi_agent_builder.models.providers.base import CompletionRequest, Message
from nvidia_multi_agent_builder.config.logging import configure_logging, get_logger

logger = get_logger(__name__)


async def test_nvidia_models():
    """Test NVIDIA API models."""
    
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        print("❌ NVIDIA_API_KEY not set. Skipping live tests.")
        return False
    
    print("🔑 NVIDIA_API_KEY found. Running live tests...")
    
    # Configure logging
    configure_logging(log_level="INFO", log_format="console")
    
    provider = NVIDIAProvider(api_key=api_key)
    
    try:
        # Health check
        print("\n📡 Testing health check...")
        healthy = await provider.health_check()
        print(f"   Health check: {'✅ PASS' if healthy else '❌ FAIL'}")
        
        if not healthy:
            print("   Provider health check failed. Check API key.")
            return False
        
        # List models
        print("\n📋 Listing available models...")
        models = await provider.get_models()
        print(f"   Found {len(models)} models:")
        for model in models:
            print(f"   - {model.id} ({model.display_name})")
        
        # Test completion with first available model
        if models:
            test_model = models[0].id
            print(f"\n🤖 Testing completion with {test_model}...")
            
            request = CompletionRequest(
                model=test_model,
                messages=[
                    Message(role="system", content="You are a helpful assistant."),
                    Message(role="user", content="Say hello in one sentence."),
                ],
                temperature=0.3,
                max_tokens=50,
            )
            
            response = await provider.complete(request)
            
            print(f"   ✅ Completion successful!")
            print(f"   Model: {response.model}")
            print(f"   Latency: {response.latency_ms:.0f}ms")
            print(f"   Content: {response.content[:100]}...")
            if response.usage:
                print(f"   Tokens: {response.usage}")
        
        # Test streaming
        if models:
            test_model = models[0].id
            print(f"\n🌊 Testing streaming with {test_model}...")
            
            request = CompletionRequest(
                model=test_model,
                messages=[
                    Message(role="user", content="Count from 1 to 5."),
                ],
                temperature=0.1,
                max_tokens=50,
                stream=True,
            )
            
            chunks = []
            async for chunk in provider.stream_complete(request):
                chunks.append(chunk)
            
            full_content = "".join(c.content or "" for c in chunks)
            print(f"   ✅ Streaming successful!")
            print(f"   Chunks: {len(chunks)}")
            print(f"   Content: {full_content[:100]}...")
        
        print("\n🎉 All live tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Live test failed: {e}")
        logger.error("live_test_failed", error=str(e), exc_info=True)
        return False
    
    finally:
        await provider.close()


async def test_all_providers():
    """Test all configured providers."""
    print("🔍 Testing all registered providers...")
    
    providers = provider_registry.get_all_providers()
    
    if not providers:
        print("   No providers configured.")
        return False
    
    results = {}
    for name, provider in providers.items():
        print(f"\n📡 Testing {name}...")
        try:
            healthy = await provider.health_check()
            results[name] = healthy
            print(f"   {'✅' if healthy else '❌'} {name}: {'Healthy' if healthy else 'Unhealthy'}")
        except Exception as e:
            results[name] = False
            print(f"   ❌ {name}: Error - {e}")
    
    print("\n📊 Provider Health Summary:")
    for name, healthy in results.items():
        status = "✅ Healthy" if healthy else "❌ Unhealthy"
        print(f"   {name}: {status}")
    
    return any(results.values())


async def main():
    """Main entry point."""
    print("=" * 60)
    print("NVIDIA Multi-Agent Builder - Live Model Tests")
    print("=" * 60)
    
    # Test NVIDIA specifically
    nvidia_ok = await test_nvidia_models()
    
    # Test all providers
    print("\n" + "=" * 60)
    await test_all_providers()
    
    print("\n" + "=" * 60)
    if nvidia_ok:
        print("✅ Live tests completed successfully!")
        sys.exit(0)
    else:
        print("❌ Some live tests failed.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())