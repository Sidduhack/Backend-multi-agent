#!/usr/bin/env python3
"""
Live benchmark script - benchmarks model latency and reliability.
Requires NVIDIA_API_KEY environment variable.
"""

import asyncio
import os
import sys
import time
import statistics
from pathlib import Path
from dataclasses import dataclass
from typing import List

sys.path.insert(0, str(Path(__file__).parent.parent))

from nvidia_multi_agent_builder.models import provider_registry
from nvidia_multi_agent_builder.models.providers.base import CompletionRequest, Message
from nvidia_multi_agent_builder.config.logging import configure_logging, get_logger

logger = get_logger(__name__)


@dataclass
class BenchmarkResult:
    model_id: str
    provider: str
    total_requests: int
    successful: int
    failed: int
    avg_latency_ms: float
    median_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    p95_latency_ms: float
    success_rate: float
    tokens_per_second: float


async def benchmark_model(
    provider,
    model_id: str,
    num_requests: int = 10,
    concurrent: int = 3,
) -> BenchmarkResult:
    """Benchmark a single model."""
    
    print(f"\n📊 Benchmarking {model_id} ({num_requests} requests, {concurrent} concurrent)...")
    
    latencies = []
    successful = 0
    failed = 0
    total_tokens = 0
    
    semaphore = asyncio.Semaphore(concurrent)
    
    async def make_request(i: int):
        nonlocal successful, failed, total_tokens
        
        async with semaphore:
            request = CompletionRequest(
                model=model_id,
                messages=[Message(role="user", content=f"Benchmark request {i}")],
                temperature=0.1,
                max_tokens=50,
            )
            
            try:
                start = time.perf_counter()
                response = await provider.complete(request)
                latency = (time.perf_counter() - start) * 1000
                
                latencies.append(latency)
                successful += 1
                if response.usage:
                    total_tokens += response.usage.get("total_tokens", 0)
                    
                print(f"   Request {i+1}/{num_requests}: ✅ {latency:.0f}ms")
            except Exception as e:
                failed += 1
                print(f"   Request {i+1}/{num_requests}: ❌ {e}")
    
    # Run all requests
    tasks = [make_request(i) for i in range(num_requests)]
    await asyncio.gather(*tasks)
    
    # Calculate statistics
    if latencies:
        avg_latency = statistics.mean(latencies)
        median_latency = statistics.median(latencies)
        min_latency = min(latencies)
        max_latency = max(latencies)
        p95_latency = statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else max_latency
    else:
        avg_latency = median_latency = min_latency = max_latency = p95_latency = 0
    
    total_time = sum(latencies) / 1000 if latencies else 0
    tokens_per_second = total_tokens / total_time if total_time > 0 else 0
    success_rate = successful / num_requests if num_requests > 0 else 0
    
    result = BenchmarkResult(
        model_id=model_id,
        provider="nvidia",
        total_requests=num_requests,
        successful=successful,
        failed=failed,
        avg_latency_ms=avg_latency,
        median_latency_ms=median_latency,
        min_latency_ms=min_latency,
        max_latency_ms=max_latency,
        p95_latency_ms=p95_latency,
        success_rate=success_rate,
        tokens_per_second=tokens_per_second,
    )
    
    return result


async def run_benchmarks():
    """Run benchmarks on all available models."""
    
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        print("❌ NVIDIA_API_KEY not set. Skipping benchmarks.")
        return []
    
    print("🔑 NVIDIA_API_KEY found. Running benchmarks...")
    configure_logging(log_level="INFO", log_format="console")
    
    nvidia = provider_registry.get_provider("nvidia")
    if not nvidia:
        print("❌ NVIDIA provider not registered")
        return []
    
    models = await nvidia.get_models()
    if not models:
        print("❌ No models available")
        return []
    
    print(f"\n📋 Found {len(models)} models to benchmark")
    
    # Configuration
    NUM_REQUESTS = int(os.getenv("BENCHMARK_REQUESTS", "10"))
    CONCURRENT = int(os.getenv("BENCHMARK_CONCURRENT", "3"))
    
    print(f"⚙️  Configuration: {NUM_REQUESTS} requests, {CONCURRENT} concurrent per model")
    
    results = []
    
    for model in models:
        model_id = model.id
        try:
            result = await benchmark_model(nvidia, model_id, NUM_REQUESTS, CONCURRENT)
            results.append(result)
            
            # Print summary
            print(f"\n📈 {model_id} Summary:")
            print(f"   Success Rate: {result.success_rate*100:.1f}% ({result.successful}/{result.total_requests})")
            print(f"   Avg Latency: {result.avg_latency_ms:.0f}ms")
            print(f"   Median: {result.median_latency_ms:.0f}ms | P95: {result.p95_latency_ms:.0f}ms")
            print(f"   Range: {result.min_latency_ms:.0f}ms - {result.max_latency_ms:.0f}ms")
            print(f"   Throughput: {result.tokens_per_second:.1f} tokens/sec")
            
        except Exception as e:
            print(f"   ❌ Benchmark failed: {e}")
    
    return results


def print_comparison(results: List[BenchmarkResult]):
    """Print comparison table."""
    if not results:
        return
    
    print("\n" + "=" * 100)
    print("BENCHMARK COMPARISON")
    print("=" * 100)
    print(f"{'Model':<45} {'Success%':>8} {'Avg(ms)':>8} {'Median':>8} {'P95':>8} {'Min':>6} {'Max':>6} {'Tok/s':>8}")
    print("-" * 100)
    
    # Sort by success rate then avg latency
    sorted_results = sorted(results, key=lambda r: (-r.success_rate, r.avg_latency_ms))
    
    for r in sorted_results:
        model_short = r.model_id[:43] + ".." if len(r.model_id) > 45 else r.model_id
        print(f"{model_short:<45} {r.success_rate*100:>7.1f}% {r.avg_latency_ms:>7.0f}ms {r.median_latency_ms:>7.0f}ms {r.p95_latency_ms:>7.0f}ms {r.min_latency_ms:>6.0f}ms {r.max_latency_ms:>6.0f}ms {r.tokens_per_second:>7.1f}")
    
    print("=" * 100)
    
    # Best models
    if results:
        best_reliability = max(results, key=lambda r: r.success_rate)
        best_speed = min(results, key=lambda r: r.avg_latency_ms)
        best_throughput = max(results, key=lambda r: r.tokens_per_second)
        
        print(f"\n🏆 Best Reliability: {best_reliability.model_id} ({best_reliability.success_rate*100:.1f}%)")
        print(f"⚡ Fastest: {best_speed.model_id} ({best_speed.avg_latency_ms:.0f}ms avg)")
        print(f"📈 Best Throughput: {best_throughput.model_id} ({best_throughput.tokens_per_second:.1f} tok/s)")


async def main():
    print("=" * 60)
    print("Live Model Benchmarks")
    print("=" * 60)
    
    results = await run_benchmarks()
    
    if results:
        print_comparison(results)
        
        # Save results
        import json
        output = {
            "timestamp": time.time(),
            "results": [
                {
                    "model_id": r.model_id,
                    "provider": r.provider,
                    "total_requests": r.total_requests,
                    "successful": r.successful,
                    "failed": r.failed,
                    "avg_latency_ms": r.avg_latency_ms,
                    "median_latency_ms": r.median_latency_ms,
                    "min_latency_ms": r.min_latency_ms,
                    "max_latency_ms": r.max_latency_ms,
                    "p95_latency_ms": r.p95_latency_ms,
                    "success_rate": r.success_rate,
                    "tokens_per_second": r.tokens_per_second,
                }
                for r in results
            ]
        }
        
        with open("benchmark_results.json", "w") as f:
            json.dump(output, f, indent=2)
        
        print(f"\n💾 Results saved to benchmark_results.json")
    
    print("\n" + "=" * 60)
    if results:
        print("✅ Benchmarks completed!")
        sys.exit(0)
    else:
        print("❌ No benchmark results.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())