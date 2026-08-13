"""Unit tests for database models."""

import pytest
from sqlalchemy.exc import IntegrityError

from nvidia_multi_agent_builder.db.models import (
    Agent,
    AgentType,
    Project,
    ProjectStatus,
    Task,
    TaskPriority,
    TaskStatus,
)


class TestProjectModel:
    """Test Project model."""

    @pytest.mark.asyncio
    async def test_create_project(self, db_session):
        """Test creating a project."""
        project = Project(
            name="Test Project",
            description="A test project",
            status=ProjectStatus.CREATED,
            requirements={"type": "web_app"},
        )
        db_session.add(project)
        await db_session.commit()
        await db_session.refresh(project)

        assert project.id is not None
        assert project.name == "Test Project"
        assert project.status == ProjectStatus.CREATED
        assert project.created_at is not None

    @pytest.mark.asyncio
    async def test_project_relationships(self, db_session):
        """Test project relationships."""
        project = Project(name="Test Project")
        db_session.add(project)
        await db_session.commit()

        # Add task
        task = Task(
            project_id=project.id,
            agent_id="test-agent",
            description="Test task",
        )
        db_session.add(task)
        await db_session.commit()

        # Refresh and check relationship - use selectinload
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        result = await db_session.execute(
            select(Project).options(selectinload(Project.tasks)).where(Project.id == project.id)
        )
        project = result.scalar_one()
        assert len(project.tasks) == 1
        assert project.tasks[0].description == "Test task"


class TestAgentModel:
    """Test Agent model."""

    @pytest.mark.asyncio
    async def test_create_agent(self, db_session):
        """Test creating an agent."""
        agent = Agent(
            agent_type=AgentType.PLANNER,
            name="Planner Agent",
            role="Plans project tasks",
            system_instructions="You are a planner...",
        )
        db_session.add(agent)
        await db_session.commit()
        await db_session.refresh(agent)

        assert agent.id is not None
        assert agent.agent_type == AgentType.PLANNER
        assert agent.is_active is True


class TestTaskModel:
    """Test Task model."""

    @pytest.mark.asyncio
    async def test_create_task(self, db_session):
        """Test creating a task."""
        project = Project(name="Test Project")
        agent = Agent(agent_type=AgentType.PLANNER, name="Planner", role="Planner")
        db_session.add_all([project, agent])
        await db_session.commit()

        task = Task(
            project_id=project.id,
            agent_id=agent.id,
            description="Test task",
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
            dependencies=["dep1", "dep2"],
            input_data={"key": "value"},
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        assert task.id is not None
        assert task.priority == TaskPriority.HIGH
        assert task.status == TaskStatus.PENDING
        assert task.dependencies == ["dep1", "dep2"]
        assert task.input_data == {"key": "value"}
        assert task.retry_count == 0
        assert task.max_retries == 3