"""Unit tests for model routing, health, and scoring."""

import pytest
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

from nvidia_multi_agent_builder.models.routing import ModelRoute, ModelRouter
from nvidia_multi_agent_builder.models.health import ModelHealth, ModelHealthState, HealthTracker
from nvidia_multi_agent_builder.models.scoring import ModelScore, ScoringEngine


class TestModelRoute:
    """Test model route configuration."""

    def test_parse_model_spec(self):
        """Test parsing provider/model spec."""
        route = ModelRoute(
            agent_type="planner",
            primary_model="nvidia/nemotron-3-ultra",
            fallback_models=["openai_compatible/gpt-4o", "local/llama-3.1-70b-instruct"],
        )

        provider, model_id = route.parse_model_spec("nvidia/nemotron-3-ultra")
        assert provider == "nvidia"
        assert model_id == "nemotron-3-ultra"

    def test_get_all_models(self):
        """Test getting all models in order."""
        route = ModelRoute(
            agent_type="planner",
            primary_model="nvidia/nemotron-3-ultra",
            fallback_models=["openai_compatible/gpt-4o", "local/llama-3.1-70b-instruct"],
        )

        all_models = route.get_all_models()
        assert len(all_models) == 3
        assert all_models[0] == "nvidia/nemotron-3-ultra"
        assert all_models[1] == "openai_compatible/gpt-4o"
        assert all_models[2] == "local/llama-3.1-70b-instruct"

    def test_invalid_spec(self):
        """Test invalid spec raises error."""
        route = ModelRoute(agent_type="test", primary_model="invalid")
        with pytest.raises(ValueError):
            route.parse_model_spec("invalid")


class TestModelRouter:
    """Test model router."""

    @pytest.fixture
    def mock_registry(self):
        registry = MagicMock()
        registry.get_provider.return_value = MagicMock()
        return registry

    @pytest.fixture
    def router(self, mock_registry):
        router = ModelRouter(mock_registry)
        router.register_route(ModelRoute(
            agent_type="planner",
            primary_model="nvidia/nemotron-3-ultra",
            fallback_models=["openai_compatible/gpt-4o"],
        ))
        router.register_route(ModelRoute(
            agent_type="frontend",
            primary_model="nvidia/nemotron-3-ultra",
            fallback_models=["openai_compatible/gpt-4o"],
        ))
        return router

    def test_get_candidate_models(self, router):
        """Test getting candidate models."""
        candidates = router.get_candidate_models("planner")
        assert len(candidates) == 2
        assert candidates[0] == ("nvidia", "nemotron-3-ultra")
        assert candidates[1] == ("openai_compatible", "gpt-4o")

    def test_get_route(self, router):
        """Test getting route."""
        route = router.get_route("planner")
        assert route is not None
        assert route.agent_type == "planner"

    def test_unknown_agent(self, router):
        """Test unknown agent returns empty."""
        candidates = router.get_candidate_models("unknown")
        assert candidates == []


class TestModelHealth:
    """Test model health tracking."""

    def test_initial_state(self):
        """Test initial health state."""
        health = ModelHealth(model_id="test-model", provider="test")
        assert health.state == ModelHealthState.HEALTHY
        assert health.is_available() is True
        assert health.get_success_rate() == 1.0

    def test_record_success(self):
        """Test recording success."""
        health = ModelHealth(model_id="test-model", provider="test")
        health.record_success(100.0)

        assert health.success_count == 1
        assert health.consecutive_failures == 0
        assert health.consecutive_successes == 1
        assert health.get_avg_latency() == 100.0

    def test_record_failure(self):
        """Test recording failure."""
        health = ModelHealth(model_id="test-model", provider="test")
        health.record_failure("timeout", "Request timed out", is_timeout=True)

        assert health.failure_count == 1
        assert health.consecutive_failures == 1
        assert health.consecutive_successes == 0
        assert health.timeout_count == 1
        assert health.last_error_type == "timeout"

    def test_degraded_after_threshold(self):
        """Test state becomes DEGRADED after threshold."""
        health = ModelHealth(model_id="test-model", provider="test", failure_threshold=3)

        health.record_failure("error", "fail 1")
        assert health.state == ModelHealthState.HEALTHY

        health.record_failure("error", "fail 2")
        assert health.state == ModelHealthState.HEALTHY

        health.record_failure("error", "fail 3")
        assert health.state == ModelHealthState.DEGRADED
        assert health.cooldown_until is not None

    def test_recovery_from_degraded(self):
        """Test recovery from DEGRADED state."""
        health = ModelHealth(
            model_id="test-model",
            provider="test",
            failure_threshold=2,
            success_threshold=2,
        )

        # Trigger DEGRADED
        health.record_failure("error", "fail 1")
        health.record_failure("error", "fail 2")
        assert health.state == ModelHealthState.DEGRADED

        # Recovery
        health.record_success(100.0)
        assert health.state == ModelHealthState.DEGRADED  # Need 2 successes

        health.record_success(100.0)
        assert health.state == ModelHealthState.HEALTHY

    def test_cooldown(self):
        """Test COOLDOWN state."""
        health = ModelHealth(
            model_id="test-model",
            provider="test",
            failure_threshold=1,
            cooldown_duration_seconds=300,
        )

        health.record_failure("error", "fail")
        assert health.state == ModelHealthState.DEGRADED

        # Second failure triggers cooldown
        health.record_failure("error", "fail 2")
        assert health.state == ModelHealthState.COOLDOWN
        assert health.is_in_cooldown() is True
        assert health.is_available() is False

    def test_cooldown_expiry(self):
        """Test cooldown expiry."""
        health = ModelHealth(
            model_id="test-model",
            provider="test",
            failure_threshold=1,
            cooldown_duration_seconds=1,  # 1 second
        )

        health.record_failure("error", "fail")
        health.record_failure("error", "fail 2")
        assert health.state == ModelHealthState.COOLDOWN

        # Manually expire cooldown
        health.cooldown_until = datetime.now(UTC) - timedelta(seconds=10)
        assert health.is_available() is True
        # Next check should recover
        health.record_success(100.0)
        assert health.state == ModelHealthState.HEALTHY


class TestHealthTracker:
    """Test health tracker."""

    @pytest.fixture
    def tracker(self):
        return HealthTracker(failure_threshold=2, cooldown_duration_seconds=300)

    def test_get_health(self, tracker):
        """Test getting health for model."""
        health = tracker.get_health("model1", "provider1")
        assert health.model_id == "model1"
        assert health.provider == "provider1"

    def test_record_success(self, tracker):
        """Test recording success."""
        tracker.record_success("model1", "provider1", 100.0)
        health = tracker.get_health("model1", "provider1")
        assert health.success_count == 1

    def test_record_failure(self, tracker):
        """Test recording failure."""
        tracker.record_failure("model1", "provider1", "timeout", "timeout", is_timeout=True)
        health = tracker.get_health("model1", "provider1")
        assert health.failure_count == 1
        assert health.timeout_count == 1

    def test_get_summary(self, tracker):
        """Test health summary."""
        tracker.record_success("model1", "provider1", 100.0)
        tracker.record_failure("model2", "provider1", "error", "error")
        tracker.record_failure("model3", "provider2", "error", "error")
        tracker.record_failure("model3", "provider2", "error", "error")

        summary = tracker.get_health_summary()
        assert summary["total"] == 3
        # model1: 1 success -> HEALTHY
        # model2: 1 failure (threshold=2) -> HEALTHY
        # model3: 2 failures (threshold=2) -> DEGRADED
        assert summary["healthy"] == 2
        assert summary["degraded"] == 1
        assert summary["cooldown"] == 0


class TestModelScore:
    """Test model scoring."""

    def test_compute_total(self):
        """Test total score computation."""
        score = ModelScore(
            model_id="test-model",
            agent_type="planner",
            reliability_score=0.8,
            latency_score=0.7,
            confidence_score=0.6,
            recency_score=0.9,
            specialization_score=0.5,
            priority_score=0.5,
        )

        total = score.compute_total()
        # 0.8*0.4 + 0.7*0.15 + 0.6*0.2 + 0.9*0.1 + 0.5*0.1 + 0.5*0.05
        # = 0.32 + 0.105 + 0.12 + 0.09 + 0.05 + 0.025 = 0.71
        assert abs(total - 0.71) < 0.01

    def test_weights_sum_to_one(self):
        """Test weights sum to 1.0."""
        score = ModelScore(model_id="test", agent_type="test")
        total_weight = sum(score.WEIGHTS.values())
        assert abs(total_weight - 1.0) < 0.001


class TestScoringEngine:
    """Test scoring engine."""

    @pytest.fixture
    def engine(self):
        return ScoringEngine()

    @pytest.fixture
    def health(self):
        return ModelHealth(
            model_id="nvidia/nemotron-3-ultra",
            provider="nvidia",
        )

    def test_update_from_health(self, engine, health):
        """Test updating score from health."""
        health.success_count = 10
        health.failure_count = 2
        health.request_count = 12
        health.total_latency_ms = 1200.0  # 100ms avg
        health.recent_latencies = [100.0] * 10

        score = engine.update_from_health("planner", "nvidia/nemotron-3-ultra", health, priority=0)

        assert score.sample_count == 12
        assert score.reliability_score > 0.5  # High success rate
        assert score.confidence_score > 0.0  # Has samples
        assert score.total_score > 0

    def test_record_outcome(self, engine):
        """Test recording outcomes for specialization."""
        engine.record_outcome("planner", "nvidia/model1", True, 100.0)
        engine.record_outcome("planner", "nvidia/model1", True, 120.0)
        engine.record_outcome("planner", "nvidia/model1", False, 200.0)

        outcomes = engine._agent_model_outcomes["planner:nvidia/model1"]
        assert len(outcomes) == 3
        assert outcomes[0]["success"] is True
        assert outcomes[2]["success"] is False

    def test_get_best_model(self, engine):
        """Test getting best model."""
        # Create scores for multiple models
        for i, model in enumerate(["model1", "model2", "model3"]):
            score = ModelScore(model_id=model, agent_type="planner")
            score.total_score = 0.5 + i * 0.1  # 0.5, 0.6, 0.7
            engine._scores[f"planner:{model}"] = score

        best = engine.get_best_model("planner", ["model1", "model2", "model3"])
        assert best == "model3"  # Highest score

    def test_get_ranked_models(self, engine):
        """Test getting ranked models."""
        for i, model in enumerate(["model1", "model2", "model3"]):
            score = ModelScore(model_id=model, agent_type="planner")
            score.total_score = 0.5 + i * 0.1
            engine._scores[f"planner:{model}"] = score

        ranked = engine.get_ranked_models("planner")
        assert len(ranked) == 3
        assert ranked[0][1] == "model3"  # Highest first
        assert ranked[2][1] == "model1"  # Lowest last

    def test_wilson_score_interval(self, engine):
        """Test Wilson score interval computation."""
        # High confidence with many samples
        health = ModelHealth(model_id="test", provider="test")
        health.success_count = 95
        health.failure_count = 5

        reliability = engine._compute_reliability_score(health)
        assert reliability > 0.85  # Should be high

        # Low confidence with few samples
        health2 = ModelHealth(model_id="test2", provider="test")
        health2.success_count = 1
        health2.failure_count = 0

        reliability2 = engine._compute_reliability_score(health2)
        assert reliability2 < reliability  # Lower due to fewer samples

    def test_confidence_score(self, engine):
        """Test confidence score based on samples."""
        assert engine._compute_confidence_score(0) == 0.0
        assert engine._compute_confidence_score(1) == 0.0
        assert engine._compute_confidence_score(5) == 0.2
        assert engine._compute_confidence_score(10) == 0.4
        assert engine._compute_confidence_score(100) == 0.9
        assert engine._compute_confidence_score(1000) == 1.0

    def test_recency_score(self, engine):
        """Test recency score decay."""
        now = datetime.now(UTC)
        health = ModelHealth(model_id="test", provider="test")

        # Recent failure
        health.last_failure_at = now - timedelta(minutes=30)
        score = engine._compute_recency_score(health)
        assert score < 0.5

        # Older failure
        health.last_failure_at = now - timedelta(hours=12)
        score = engine._compute_recency_score(health)
        assert 0.5 < score < 0.8

        # Old failure
        health.last_failure_at = now - timedelta(days=7)
        score = engine._compute_recency_score(health)
        assert score == 1.0

        # No failures
        health.last_failure_at = None
        score = engine._compute_recency_score(health)
        assert score == 1.0