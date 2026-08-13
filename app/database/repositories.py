from typing import List, Optional, Dict, Any
from uuid import uuid4
from datetime import datetime
from sqlalchemy import select, update, delete, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.database import (
    Project,
    Agent,
    Model,
    ModelRoute,
    ModelHealth,
    ModelObservation,
    ModelScore,
    Task,
    TaskDependency,
    Event,
    ProjectMemory,
    AgentMemory,
    Artifact,
    Checkpoint,
    ProjectStatus,
    TaskStatus,
    TaskPriority,
    ModelHealthStatus,
    EventType,
)


class ProjectRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, project: Project) -> Project:
        self.session.add(project)
        await self.session.flush()
        return project

    async def get(self, project_id: str) -> Optional[Project]:
        result = await self.session.execute(
            select(Project).where(Project.id == project_id)
        )
        return result.scalar_one_or_none()

    async def get_with_relations(self, project_id: str) -> Optional[Project]:
        result = await self.session.execute(
            select(Project)
            .options(
                selectinload(Project.tasks),
                selectinload(Project.events),
                selectinload(Project.memory),
                selectinload(Project.artifacts),
            )
            .where(Project.id == project_id)
        )
        return result.scalar_one_or_none()

    async def list(self, status: Optional[ProjectStatus] = None, limit: int = 100, offset: int = 0) -> List[Project]:
        query = select(Project).order_by(Project.created_at.desc()).limit(limit).offset(offset)
        if status:
            query = query.where(Project.status == status)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update(self, project_id: str, data: Dict[str, Any]) -> Optional[Project]:
        project = await self.get(project_id)
        if not project:
            return None
        for key, value in data.items():
            if hasattr(project, key):
                setattr(project, key, value)
        project.updated_at = datetime.utcnow()
        await self.session.flush()
        return project

    async def delete(self, project_id: str) -> bool:
        project = await self.get(project_id)
        if not project:
            return False
        await self.session.delete(project)
        await self.session.flush()
        return True


class AgentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, agent: Agent) -> Agent:
        self.session.add(agent)
        await self.session.flush()
        return agent

    async def get(self, agent_id: str) -> Optional[Agent]:
        result = await self.session.execute(
            select(Agent).where(Agent.id == agent_id)
        )
        return result.scalar_one_or_none()

    async def get_with_routes(self, agent_id: str) -> Optional[Agent]:
        result = await self.session.execute(
            select(Agent)
            .options(selectinload(Agent.model_routes).selectinload(ModelRoute.model))
            .where(Agent.id == agent_id)
        )
        return result.scalar_one_or_none()

    async def list(self, active_only: bool = True) -> List[Agent]:
        query = select(Agent).order_by(Agent.priority.desc(), Agent.name)
        if active_only:
            query = query.where(Agent.is_active == True)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update(self, agent_id: str, data: Dict[str, Any]) -> Optional[Agent]:
        agent = await self.get(agent_id)
        if not agent:
            return None
        for key, value in data.items():
            if hasattr(agent, key):
                setattr(agent, key, value)
        agent.updated_at = datetime.utcnow()
        await self.session.flush()
        return agent

    async def delete(self, agent_id: str) -> bool:
        agent = await self.get(agent_id)
        if not agent:
            return False
        await self.session.delete(agent)
        await self.session.flush()
        return True


class ModelRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, model: Model) -> Model:
        self.session.add(model)
        await self.session.flush()
        return model

    async def get(self, model_id: str) -> Optional[Model]:
        result = await self.session.execute(
            select(Model).where(Model.id == model_id)
        )
        return result.scalar_one_or_none()

    async def get_with_health(self, model_id: str) -> Optional[Model]:
        result = await self.session.execute(
            select(Model)
            .options(selectinload(Model.health))
            .where(Model.id == model_id)
        )
        return result.scalar_one_or_none()

    async def list(self, active_only: bool = True, provider: Optional[str] = None) -> List[Model]:
        query = select(Model).order_by(Model.name)
        if active_only:
            query = query.where(Model.is_active == True)
        if provider:
            query = query.where(Model.provider == provider)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update(self, model_id: str, data: Dict[str, Any]) -> Optional[Model]:
        model = await self.get(model_id)
        if not model:
            return None
        for key, value in data.items():
            if hasattr(model, key):
                setattr(model, key, value)
        model.updated_at = datetime.utcnow()
        await self.session.flush()
        return model

    async def delete(self, model_id: str) -> bool:
        model = await self.get(model_id)
        if not model:
            return False
        await self.session.delete(model)
        await self.session.flush()
        return True


class ModelRouteRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, route: ModelRoute) -> ModelRoute:
        self.session.add(route)
        await self.session.flush()
        return route

    async def get_by_agent(self, agent_id: str) -> List[ModelRoute]:
        result = await self.session.execute(
            select(ModelRoute)
            .options(selectinload(ModelRoute.model))
            .where(ModelRoute.agent_id == agent_id)
            .order_by(ModelRoute.priority.desc())
        )
        return list(result.scalars().all())

    async def get_primary(self, agent_id: str) -> Optional[ModelRoute]:
        result = await self.session.execute(
            select(ModelRoute)
            .options(selectinload(ModelRoute.model))
            .where(ModelRoute.agent_id == agent_id, ModelRoute.is_primary == True)
        )
        return result.scalar_one_or_none()

    async def get_fallbacks(self, agent_id: str) -> List[ModelRoute]:
        result = await self.session.execute(
            select(ModelRoute)
            .options(selectinload(ModelRoute.model))
            .where(ModelRoute.agent_id == agent_id, ModelRoute.is_fallback == True)
            .order_by(ModelRoute.priority.desc())
        )
        return list(result.scalars().all())

    async def delete(self, route_id: str) -> bool:
        route = await self.session.get(ModelRoute, route_id)
        if not route:
            return False
        await self.session.delete(route)
        await self.session.flush()
        return True


class ModelHealthRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, model_id: str) -> Optional[ModelHealth]:
        result = await self.session.execute(
            select(ModelHealth).where(ModelHealth.model_id == model_id)
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, model_id: str) -> ModelHealth:
        health = await self.get(model_id)
        if not health:
            health = ModelHealth(model_id=model_id)
            self.session.add(health)
            await self.session.flush()
        return health

    async def update(self, model_id: str, data: Dict[str, Any]) -> ModelHealth:
        health = await self.get_or_create(model_id)
        for key, value in data.items():
            if hasattr(health, key):
                setattr(health, key, value)
        health.updated_at = datetime.utcnow()
        await self.session.flush()
        return health

    async def record_success(self, model_id: str, latency_ms: float) -> ModelHealth:
        health = await self.get_or_create(model_id)
        health.success_count += 1
        health.consecutive_failures = 0
        health.last_success = datetime.utcnow()
        health.sample_count += 1

        # Update average latency
        if health.average_latency == 0:
            health.average_latency = latency_ms
        else:
            health.average_latency = (health.average_latency * (health.sample_count - 1) + latency_ms) / health.sample_count

        health.recent_latency = latency_ms
        health.availability = min(1.0, health.availability + 0.01)
        health.updated_at = datetime.utcnow()

        if health.status == ModelHealthStatus.DEGRADED and health.consecutive_failures == 0:
            health.status = ModelHealthStatus.HEALTHY

        await self.session.flush()
        return health

    async def record_failure(self, model_id: str, error_type: str, latency_ms: Optional[float] = None) -> ModelHealth:
        health = await self.get_or_create(model_id)
        health.failure_count += 1
        health.consecutive_failures += 1
        health.last_failure = datetime.utcnow()
        health.sample_count += 1

        if error_type == "timeout":
            health.timeout_count += 1
        else:
            health.error_count += 1

        if latency_ms:
            health.recent_latency = latency_ms

        health.availability = max(0.0, health.availability - 0.05)

        if health.consecutive_failures >= 3:
            health.status = ModelHealthStatus.DEGRADED
        if health.consecutive_failures >= 5:
            health.status = ModelHealthStatus.COOLDOWN
            health.cooldown_until = datetime.utcnow()

        await self.session.flush()
        return health

    async def list_healthy(self) -> List[ModelHealth]:
        result = await self.session.execute(
            select(ModelHealth).where(ModelHealth.status == ModelHealthStatus.HEALTHY)
        )
        return list(result.scalars().all())


class ModelObservationRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, observation: ModelObservation) -> ModelObservation:
        self.session.add(observation)
        await self.session.flush()
        return observation

    async def get_recent(self, model_id: str, limit: int = 100) -> List[ModelObservation]:
        result = await self.session.execute(
            select(ModelObservation)
            .where(ModelObservation.model_id == model_id)
            .order_by(ModelObservation.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_agent_model(self, agent_id: str, model_id: str, limit: int = 100) -> List[ModelObservation]:
        result = await self.session.execute(
            select(ModelObservation)
            .where(ModelObservation.agent_id == agent_id, ModelObservation.model_id == model_id)
            .order_by(ModelObservation.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_success_rate(self, model_id: str, agent_id: Optional[str] = None, since: Optional[datetime] = None) -> float:
        query = select(
            func.count(ModelObservation.id).filter(ModelObservation.success == True).label("successes"),
            func.count(ModelObservation.id).label("total")
        ).where(ModelObservation.model_id == model_id)

        if agent_id:
            query = query.where(ModelObservation.agent_id == agent_id)
        if since:
            query = query.where(ModelObservation.timestamp >= since)

        result = await self.session.execute(query)
        row = result.first()
        if row and row.total > 0:
            return row.successes / row.total
        return 0.0


class ModelScoreRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, model_id: str, agent_id: str) -> Optional[ModelScore]:
        result = await self.session.execute(
            select(ModelScore).where(ModelScore.model_id == model_id, ModelScore.agent_id == agent_id)
        )
        return result.scalar_one_or_none()

    async def upsert(self, score: ModelScore) -> ModelScore:
        existing = await self.get(score.model_id, score.agent_id)
        if existing:
            existing.reliability_score = score.reliability_score
            existing.latency_score = score.latency_score
            existing.confidence_score = score.confidence_score
            existing.composite_score = score.composite_score
            existing.sample_size = score.sample_size
            existing.last_calculated = datetime.utcnow()
            await self.session.flush()
            return existing
        else:
            self.session.add(score)
            await self.session.flush()
            return score

    async def get_best_for_agent(self, agent_id: str, exclude_models: Optional[List[str]] = None) -> Optional[ModelScore]:
        query = select(ModelScore).where(ModelScore.agent_id == agent_id).order_by(ModelScore.composite_score.desc())
        if exclude_models:
            query = query.where(ModelScore.model_id.notin_(exclude_models))
        result = await self.session.execute(query)
        return result.scalar_one_or_none()


class TaskRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, task: Task) -> Task:
        self.session.add(task)
        await self.session.flush()
        return task

    async def get(self, task_id: str) -> Optional[Task]:
        result = await self.session.execute(
            select(Task).where(Task.id == task_id)
        )
        return result.scalar_one_or_none()

    async def get_with_relations(self, task_id: str) -> Optional[Task]:
        result = await self.session.execute(
            select(Task)
            .options(
                selectinload(Task.dependencies).selectinload(TaskDependency.depends_on),
                selectinload(Task.dependents).selectinload(TaskDependency.task),
            )
            .where(Task.id == task_id)
        )
        return result.scalar_one_or_none()

    async def list_by_project(self, project_id: str, status: Optional[TaskStatus] = None) -> List[Task]:
        query = select(Task).where(Task.project_id == project_id).order_by(Task.priority.desc(), Task.created_at)
        if status:
            query = query.where(Task.status == status)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def list_ready_to_run(self, project_id: str) -> List[Task]:
        # Get tasks that are pending and have all dependencies completed
        subquery = select(TaskDependency.task_id).where(
            TaskDependency.depends_on_id.in_(
                select(Task.id).where(Task.project_id == project_id, Task.status != TaskStatus.COMPLETED)
            )
        )
        query = select(Task).where(
            Task.project_id == project_id,
            Task.status == TaskStatus.PENDING,
            Task.id.notin_(subquery),
        ).order_by(Task.priority.desc(), Task.created_at)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update(self, task_id: str, data: Dict[str, Any]) -> Optional[Task]:
        task = await self.get(task_id)
        if not task:
            return None
        for key, value in data.items():
            if hasattr(task, key):
                setattr(task, key, value)
        task.updated_at = datetime.utcnow()
        await self.session.flush()
        return task

    async def update_status(self, task_id: str, status: TaskStatus, error: Optional[str] = None) -> Optional[Task]:
        task = await self.get(task_id)
        if not task:
            return None
        task.status = status
        task.updated_at = datetime.utcnow()
        if status == TaskStatus.RUNNING and not task.started_at:
            task.started_at = datetime.utcnow()
        elif status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
            task.completed_at = datetime.utcnow()
        if error:
            task.error = error
        await self.session.flush()
        return task


class TaskDependencyRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, dependency: TaskDependency) -> TaskDependency:
        self.session.add(dependency)
        await self.session.flush()
        return dependency

    async def get_dependencies(self, task_id: str) -> List[TaskDependency]:
        result = await self.session.execute(
            select(TaskDependency)
            .options(selectinload(TaskDependency.depends_on))
            .where(TaskDependency.task_id == task_id)
        )
        return list(result.scalars().all())

    async def delete(self, task_id: str, depends_on_id: str) -> bool:
        result = await self.session.execute(
            select(TaskDependency).where(
                TaskDependency.task_id == task_id,
                TaskDependency.depends_on_id == depends_on_id,
            )
        )
        dep = result.scalar_one_or_none()
        if not dep:
            return False
        await self.session.delete(dep)
        await self.session.flush()
        return True


class EventRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, event: Event) -> Event:
        self.session.add(event)
        await self.session.flush()
        return event

    async def list_by_project(self, project_id: str, limit: int = 100, offset: int = 0) -> List[Event]:
        result = await self.session.execute(
            select(Event)
            .where(Event.project_id == project_id)
            .order_by(Event.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def list_by_type(self, event_type: EventType, limit: int = 100) -> List[Event]:
        result = await self.session.execute(
            select(Event)
            .where(Event.event_type == event_type)
            .order_by(Event.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())


class ProjectMemoryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def set(self, project_id: str, key: str, value: Dict[str, Any], category: Optional[str] = None, importance: int = 50) -> ProjectMemory:
        existing = await self.get(project_id, key)
        if existing:
            existing.value = value
            existing.category = category
            existing.importance = importance
            existing.updated_at = datetime.utcnow()
            await self.session.flush()
            return existing
        else:
            memory = ProjectMemory(
                id=str(uuid4()),
                project_id=project_id,
                key=key,
                value=value,
                category=category,
                importance=importance,
            )
            self.session.add(memory)
            await self.session.flush()
            return memory

    async def get(self, project_id: str, key: str) -> Optional[ProjectMemory]:
        result = await self.session.execute(
            select(ProjectMemory).where(ProjectMemory.project_id == project_id, ProjectMemory.key == key)
        )
        return result.scalar_one_or_none()

    async def get_by_category(self, project_id: str, category: str) -> List[ProjectMemory]:
        result = await self.session.execute(
            select(ProjectMemory)
            .where(ProjectMemory.project_id == project_id, ProjectMemory.category == category)
            .order_by(ProjectMemory.importance.desc())
        )
        return list(result.scalars().all())

    async def list(self, project_id: str) -> List[ProjectMemory]:
        result = await self.session.execute(
            select(ProjectMemory).where(ProjectMemory.project_id == project_id).order_by(ProjectMemory.importance.desc())
        )
        return list(result.scalars().all())


class AgentMemoryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def set(self, agent_id: str, project_id: str, key: str, value: Dict[str, Any], category: Optional[str] = None) -> AgentMemory:
        existing = await self.get(agent_id, project_id, key)
        if existing:
            existing.value = value
            existing.category = category
            existing.updated_at = datetime.utcnow()
            await self.session.flush()
            return existing
        else:
            memory = AgentMemory(
                id=str(uuid4()),
                agent_id=agent_id,
                project_id=project_id,
                key=key,
                value=value,
                category=category,
            )
            self.session.add(memory)
            await self.session.flush()
            return memory

    async def get(self, agent_id: str, project_id: str, key: str) -> Optional[AgentMemory]:
        result = await self.session.execute(
            select(AgentMemory).where(
                AgentMemory.agent_id == agent_id,
                AgentMemory.project_id == project_id,
                AgentMemory.key == key,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_category(self, agent_id: str, project_id: str, category: str) -> List[AgentMemory]:
        result = await self.session.execute(
            select(AgentMemory).where(
                AgentMemory.agent_id == agent_id,
                AgentMemory.project_id == project_id,
                AgentMemory.category == category,
            )
        )
        return list(result.scalars().all())


class ArtifactRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, artifact: Artifact) -> Artifact:
        self.session.add(artifact)
        await self.session.flush()
        return artifact

    async def list_by_project(self, project_id: str, type_filter: Optional[str] = None) -> List[Artifact]:
        query = select(Artifact).where(Artifact.project_id == project_id)
        if type_filter:
            query = query.where(Artifact.type == type_filter)
        result = await self.session.execute(query)
        return list(result.scalars().all())


class CheckpointRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, checkpoint: Checkpoint) -> Checkpoint:
        self.session.add(checkpoint)
        await self.session.flush()
        return checkpoint

    async def get_latest(self, project_id: str) -> Optional[Checkpoint]:
        result = await self.session.execute(
            select(Checkpoint)
            .where(Checkpoint.project_id == project_id)
            .order_by(Checkpoint.created_at.desc())
        )
        return result.scalar_one_or_none()