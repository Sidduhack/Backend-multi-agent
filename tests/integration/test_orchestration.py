"""Integration tests for full orchestration workflows."""

from __future__ import annotations

import asyncio
import pytest
from uuid import uuid4

from nvidia_multi_agent_builder.db import session_context
from nvidia_multi_agent_builder.db.models import (
    Project,
    ProjectStatus,
    Task,
    TaskStatus,
    TaskPriority,
    AgentType,
    Agent,
    Model,
    EventLog,
)
from nvidia_multi_agent_builder.orchestration import Orchestrator
from nvidia_multi_agent_builder.models import provider_registry, health_tracker, scoring_engine
from nvidia_multi_agent_builder.agents import register_all_agents, BaseAgent
from nvidia_multi_agent_builder.core.events import EventType, Event


class MockAgent(BaseAgent):
    """Mock agent for testing."""
    
    agent_type = AgentType.PLANNER
    name = "Mock Planner"
    description = "Mock planner for testing"
    
    async def execute(self, task: Task, context: dict) -> "AgentResult":
        from nvidia_multi_agent_builder.agents.base import AgentResult
        return AgentResult(
            success=True,
            output={"status": "completed", "message": "Mock execution"},
            model_used="mock-model",
        )


class TestOrchestration:
    """Test full project orchestration workflow."""

    @pytest.mark.asyncio
    async def test_project_creation_and_start(self, db_session):
        """Test creating and starting a project."""
        orchestrator = Orchestrator()
        await orchestrator.start()

        try:
            # Create project
            project = await orchestrator.create_project(
                name="Test Project",
                description="Integration test project",
                requirements={"type": "web_app"},
            )

            assert project.id is not None
            assert project.name == "Test Project"
            assert project.status == ProjectStatus.CREATED

            # Start project
            await orchestrator.start_project(project.id)

            # Verify project status
            async with session_context() as session:
                db_project = await session.get(Project, project.id)
                assert db_project.status == ProjectStatus.PLANNING
                assert db_project.started_at is not None

                # Check initial task was created
                from sqlalchemy import text
                tasks = await session.execute(
                    text("SELECT * FROM tasks WHERE project_id = :project_id"),
                    {"project_id": project.id}
                )
                task_list = list(tasks)
                assert len(task_list) >= 1
                assert task_list[0].agent_id == "planner"

        finally:
            await orchestrator.stop()

    @pytest.mark.asyncio
    async def test_task_dependency_resolution(self, db_session):
        """Test task dependency graph resolution."""
        # Create project
        project = Project(
            name="Dependency Test",
            status=ProjectStatus.RUNNING,
        )
        db_session.add(project)
        await db_session.commit()

        # Create tasks with dependencies
        task1 = Task(
            project_id=project.id,
            agent_id="planner",
            description="Task 1 - no deps",
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
        )
        db_session.add(task1)
        await db_session.flush()  # Get task1.id
        
        task2 = Task(
            project_id=project.id,
            agent_id="architect",
            description="Task 2 - depends on task1",
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
            dependencies=[task1.id],
        )
        db_session.add(task2)
        await db_session.flush()  # Get task2.id
        
        task3 = Task(
            project_id=project.id,
            agent_id="frontend",
            description="Task 3 - depends on task2",
            priority=TaskPriority.NORMAL,
            status=TaskStatus.PENDING,
            dependencies=[task2.id],
        )

        db_session.add_all([task1, task2, task3])
        await db_session.commit()

        # Test dependency resolution
        from nvidia_multi_agent_builder.orchestration.task_queue import TaskQueue
        queue = TaskQueue(max_concurrent=10)

        await queue.add_task(task1)
        await queue.add_task(task2)
        await queue.add_task(task3)

        # Initially only task1 should be ready
        ready = await queue.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == task1.id

        # Complete task1
        await queue.complete_task(task1.id, True)

        # Now task2 should be ready
        ready = await queue.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == task2.id

        # Complete task2
        await queue.complete_task(task2.id, True)

        # Now task3 should be ready
        ready = await queue.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == task3.id

    @pytest.mark.asyncio
    async def test_event_publishing(self, db_session):
        """Test event system integration."""
        from nvidia_multi_agent_builder.core.events import publish_event, EventType

        project = Project(name="Event Test", status=ProjectStatus.CREATED)
        db_session.add(project)
        await db_session.commit()

        # Publish event
        await publish_event(
            EventType.PROJECT_STARTED,
            {"project_id": project.id, "name": project.name},
            source="test",
        )

        # Verify event was stored
        async with get_session() as session:
            events = await session.execute(
                "SELECT * FROM event_logs WHERE project_id = ?",
                (project.id,)
            )
            event_list = list(events)
            assert len(event_list) >= 1
            assert event_list[0].event_type == "project.started"

    @pytest.mark.asyncio
    async def test_project_status_transitions(self, db_session):
        """Test valid project status transitions."""
        from nvidia_multi_agent_builder.orchestration.state_machine import StateMachine

        project = Project(name="Status Test", status=ProjectStatus.CREATED)
        db_session.add(project)
        await db_session.commit()

        # Valid transitions from CREATED
        assert StateMachine.can_transition_project(ProjectStatus.CREATED, ProjectStatus.PLANNING)
        assert StateMachine.can_transition_project(ProjectStatus.CREATED, ProjectStatus.CANCELLED)
        assert not StateMachine.can_transition_project(ProjectStatus.CREATED, ProjectStatus.RUNNING)

        # Transition to PLANNING
        project.status = ProjectStatus.PLANNING
        await db_session.commit()

        # Valid transitions from PLANNING
        assert StateMachine.can_transition_project(ProjectStatus.PLANNING, ProjectStatus.RUNNING)
        assert StateMachine.can_transition_project(ProjectStatus.PLANNING, ProjectStatus.CANCELLED)

        # Transition to RUNNING
        project.status = ProjectStatus.RUNNING
        await db_session.commit()

        # Valid transitions from RUNNING
        assert StateMachine.can_transition_project(ProjectStatus.RUNNING, ProjectStatus.COMPLETED)
        assert StateMachine.can_transition_project(ProjectStatus.RUNNING, ProjectStatus.FAILED)
        assert StateMachine.can_transition_project(ProjectStatus.RUNNING, ProjectStatus.PAUSED)
        assert StateMachine.can_transition_project(ProjectStatus.RUNNING, ProjectStatus.CANCELLED)


class TestModelIntegration:
    """Test model provider integration."""

    @pytest.mark.asyncio
    async def test_provider_registration(self):
        """Test provider registry."""
        providers = provider_registry.get_all_providers()
        assert len(providers) >= 0  # May be 0 if no keys configured

    @pytest.mark.asyncio
    async def test_model_health_tracking(self):
        """Test health tracking integration."""
        # Record some events
        health_tracker.record_success("test-model", "nvidia", 100.0)
        health_tracker.record_success("test-model", "nvidia", 120.0)
        health_tracker.record_failure("test-model", "nvidia", "timeout", "timeout error", is_timeout=True)

        health = health_tracker.get_health("test-model", "nvidia")
        assert health.success_count == 2
        assert health.failure_count == 1
        assert health.timeout_count == 1

    @pytest.mark.asyncio
    async def test_scoring_engine_integration(self):
        """Test scoring engine with health data."""
        health = health_tracker.get_health("score-test-model", "nvidia")
        health.success_count = 10
        health.failure_count = 1
        health.request_count = 11
        health.total_latency_ms = 1100.0
        health.recent_latencies = [100.0] * 10

        score = scoring_engine.update_from_health("planner", "nvidia/score-test-model", health, priority=0)
        
        assert score.sample_count == 11
        assert score.reliability_score > 0.8
        assert score.total_score > 0


class TestAgentIntegration:
    """Test agent system integration."""

    @pytest.mark.asyncio
    async def test_agent_registration(self):
        """Test all agents register correctly."""
        register_all_agents()
        
        from nvidia_multi_agent_builder.agents import agent_registry
        agent_types = agent_registry.list_agent_types()
        
        assert len(agent_types) == 18
        assert AgentType.PLANNER in agent_types
        assert AgentType.SOUND_ENGINEER in agent_types

    @pytest.mark.asyncio
    async def test_agent_creation(self):
        """Test creating agent instances."""
        from nvidia_multi_agent_builder.agents import agent_registry, register_all_agents
        
        register_all_agents()
        
        agent = agent_registry.create_agent(AgentType.PLANNER)
        assert agent is not None
        assert agent.agent_type == AgentType.PLANNER

    @pytest.mark.asyncio
    async def test_agent_memory(self):
        """Test agent memory persistence."""
        from nvidia_multi_agent_builder.agents import agent_registry, register_all_agents
        from nvidia_multi_agent_builder.memory import get_agent_memory
        
        register_all_agents()
        agent = agent_registry.create_agent(AgentType.PLANNER)
        
        memory = get_agent_memory(agent.agent_id)
        
        # Store memory
        await memory.set("test_key", {"data": "value"}, category="test")
        
        # Retrieve memory
        retrieved = await memory.get("test_key")
        assert retrieved == {"data": "value"}

    @pytest.mark.asyncio
    async def test_project_memory(self):
        """Test project memory persistence."""
        from nvidia_multi_agent_builder.memory import get_project_memory
        
        project_id = str(uuid4())
        memory = get_project_memory(project_id)
        
        await memory.set("requirements", {"type": "web", "features": ["auth", "api"]})
        retrieved = await memory.get("requirements")
        
        assert retrieved["type"] == "web"
        assert "auth" in retrieved["features"]


class TestSandboxIntegration:
    """Test sandbox execution."""

    @pytest.mark.asyncio
    async def test_noop_sandbox(self):
        """Test noop sandbox execution."""
        from nvidia_multi_agent_builder.core.sandbox import create_sandbox, SandboxLimits
        
        sandbox = create_sandbox("none")
        result = await sandbox.execute("echo hello", limits=SandboxLimits(timeout_seconds=5))
        
        assert result.return_code == 0
        assert "NOOP" in result.stdout

    @pytest.mark.asyncio
    async def test_process_sandbox(self):
        """Test process sandbox execution."""
        from nvidia_multi_agent_builder.core.sandbox import create_sandbox, SandboxLimits
        
        sandbox = create_sandbox("process")
        result = await sandbox.execute("echo hello world", limits=SandboxLimits(timeout_seconds=5))
        
        assert result.return_code == 0
        assert "hello world" in result.stdout


class TestSoundIntegration:
    """Test sound system integration."""

    @pytest.mark.asyncio
    async def test_sound_engineer_agent(self):
        """Test sound engineer agent."""
        from nvidia_multi_agent_builder.sound import sound_engineer, AudioEventType
        
        # Test event mapping
        from nvidia_multi_agent_builder.core.events import Event, EventType
        event = Event(
            type=EventType.TASK_COMPLETED,
            payload={"task_id": "123"},
            source="test"
        )
        
        audio_event = sound_engineer.map_event_to_audio(event)
        assert audio_event is not None
        assert audio_event.event_type == AudioEventType.TASK_COMPLETED

    @pytest.mark.asyncio
    async def test_asset_registry(self):
        """Test audio asset registry."""
        from nvidia_multi_agent_builder.sound import sound_engineer, AudioEventType
        
        # Check default assets exist
        assert sound_engineer.get_asset(AudioEventType.SUCCESS) is not None
        assert sound_engineer.get_asset(AudioEventType.ERROR) is not None
        assert sound_engineer.get_asset(AudioEventType.TASK_COMPLETED) is not None

    @pytest.mark.asyncio
    async def test_sonic_identity(self):
        """Test sonic identity design."""
        from nvidia_multi_agent_builder.sound import sound_engineer
        
        identity = sound_engineer.design_sonic_identity("ecommerce")
        assert identity["palette"] == "warm"
        assert identity["style"] == "friendly"
        
        identity = sound_engineer.design_sonic_identity("dashboard")
        assert identity["palette"] == "cool"
        assert identity["style"] == "professional"

    @pytest.mark.asyncio
    async def test_asset_manifest(self):
        """Test asset manifest generation."""
        from nvidia_multi_agent_builder.sound import sound_engineer
        
        manifest = sound_engineer.get_asset_manifest()
        assert len(manifest) > 0
        
        for asset in manifest:
            assert "event_type" in asset
            assert "asset_id" in asset
            assert "duration_ms" in asset
            assert "priority" in asset


class TestEndToEnd:
    """End-to-end integration tests."""

    @pytest.mark.asyncio
    async def test_full_project_lifecycle(self, db_session):
        """Test complete project from creation to completion."""
        orchestrator = Orchestrator(max_concurrent_tasks=5)
        await orchestrator.start()

        try:
            # Create project
            project = await orchestrator.create_project(
                name="E2E Test Project",
                requirements={"type": "simple", "features": ["test"]},
            )

            # Start project
            await orchestrator.start_project(project.id)

            # Wait a bit for processing
            await asyncio.sleep(1)

            # Check project status
            status = await orchestrator.get_project_status(project.id)
            assert status["project_id"] == project.id
            assert status["name"] == "E2E Test Project"
            assert len(status["tasks"]) >= 1

        finally:
            await orchestrator.stop()

    @pytest.mark.asyncio
    async def test_concurrent_projects(self, db_session):
        """Test running multiple projects concurrently."""
        orchestrator = Orchestrator(max_concurrent_tasks=10)
        await orchestrator.start()

        try:
            # Create multiple projects
            projects = []
            for i in range(3):
                project = await orchestrator.create_project(
                    name=f"Concurrent Project {i}",
                    requirements={"type": "test"},
                )
                projects.append(project)
                await orchestrator.start_project(project.id)

            await asyncio.sleep(1)

            # All should have tasks
            for project in projects:
                status = await orchestrator.get_project_status(project.id)
                assert len(status["tasks"]) >= 1

        finally:
            await orchestrator.stop()