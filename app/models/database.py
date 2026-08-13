from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional
from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Enum,
    Index,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class ProjectStatus(PyEnum):
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskStatus(PyEnum):
    PENDING = "pending"
    RUNNING = "running"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(PyEnum):
    LOW = 0
    NORMAL = 50
    HIGH = 100
    CRITICAL = 200


class ModelHealthStatus(PyEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    COOLDOWN = "cooldown"


class EventType(PyEnum):
    PROJECT_CREATED = "project_created"
    PROJECT_STARTED = "project_started"
    PROJECT_COMPLETED = "project_completed"
    PROJECT_FAILED = "project_failed"
    TASK_CREATED = "task_created"
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    AGENT_STARTED = "agent_started"
    AGENT_COMPLETED = "agent_completed"
    AGENT_FAILED = "agent_failed"
    MODEL_SELECTED = "model_selected"
    MODEL_SUCCESS = "model_success"
    MODEL_FAILURE = "model_failure"
    MODEL_FALLBACK = "model_fallback"
    MODEL_COOLDOWN = "model_cooldown"
    MODEL_RECOVERED = "model_recovered"
    BUILD_STARTED = "build_started"
    BUILD_COMPLETED = "build_completed"
    TEST_STARTED = "test_started"
    TEST_COMPLETED = "test_completed"
    REVIEW_REQUIRED = "review_required"


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(Enum(ProjectStatus), default=ProjectStatus.CREATED, nullable=False)
    requirements = Column(SQLiteJSON, nullable=True)
    architecture = Column(SQLiteJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error = Column(Text, nullable=True)

    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    events = relationship("Event", back_populates="project", cascade="all, delete-orphan")
    memory = relationship("ProjectMemory", back_populates="project", cascade="all, delete-orphan")
    artifacts = relationship("Artifact", back_populates="project", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_projects_status", "status"),)


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    role = Column(String(255), nullable=False)
    capabilities = Column(SQLiteJSON, nullable=False)
    preferred_model_route = Column(String(128), nullable=True)
    fallback_models = Column(SQLiteJSON, nullable=True)
    system_instructions = Column(Text, nullable=True)
    required_tools = Column(SQLiteJSON, nullable=True)
    input_schema = Column(SQLiteJSON, nullable=True)
    output_schema = Column(SQLiteJSON, nullable=True)
    permissions = Column(SQLiteJSON, nullable=True)
    task_type = Column(String(64), nullable=True)
    priority = Column(Integer, default=50, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    model_routes = relationship("ModelRoute", back_populates="agent")
    memories = relationship("AgentMemory", back_populates="agent", cascade="all, delete-orphan")


class Model(Base):
    __tablename__ = "models"

    id = Column(String(128), primary_key=True)
    name = Column(String(255), nullable=False)
    provider = Column(String(64), nullable=False)
    capabilities = Column(SQLiteJSON, nullable=False)
    max_tokens = Column(Integer, nullable=True)
    context_window = Column(Integer, nullable=True)
    supports_streaming = Column(Boolean, default=True, nullable=False)
    supports_structured_output = Column(Boolean, default=False, nullable=False)
    supports_tools = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    health = relationship("ModelHealth", back_populates="model", uselist=False, cascade="all, delete-orphan")
    observations = relationship("ModelObservation", back_populates="model", cascade="all, delete-orphan")
    scores = relationship("ModelScore", back_populates="model", uselist=False, cascade="all, delete-orphan")
    routes = relationship("ModelRoute", back_populates="model")


class ModelRoute(Base):
    __tablename__ = "model_routes"

    id = Column(String(64), primary_key=True)
    agent_id = Column(String(64), ForeignKey("agents.id"), nullable=False)
    model_id = Column(String(128), ForeignKey("models.id"), nullable=False)
    priority = Column(Integer, default=0, nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    is_fallback = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    agent = relationship("Agent", back_populates="model_routes")
    model = relationship("Model", back_populates="routes")

    __table_args__ = (
        UniqueConstraint("agent_id", "model_id", name="uq_agent_model"),
        Index("ix_model_routes_agent_priority", "agent_id", "priority"),
    )


class ModelHealth(Base):
    __tablename__ = "model_health"

    model_id = Column(String(128), ForeignKey("models.id"), primary_key=True)
    success_count = Column(Integer, default=0, nullable=False)
    failure_count = Column(Integer, default=0, nullable=False)
    consecutive_failures = Column(Integer, default=0, nullable=False)
    timeout_count = Column(Integer, default=0, nullable=False)
    error_count = Column(Integer, default=0, nullable=False)
    average_latency = Column(Float, default=0.0, nullable=False)
    recent_latency = Column(Float, default=0.0, nullable=False)
    last_success = Column(DateTime, nullable=True)
    last_failure = Column(DateTime, nullable=True)
    cooldown_until = Column(DateTime, nullable=True)
    availability = Column(Float, default=1.0, nullable=False)
    sample_count = Column(Integer, default=0, nullable=False)
    status = Column(Enum(ModelHealthStatus), default=ModelHealthStatus.HEALTHY, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    model = relationship("Model", back_populates="health")

    __table_args__ = (Index("ix_model_health_status", "status"),)


class ModelObservation(Base):
    __tablename__ = "model_observations"

    id = Column(String(36), primary_key=True)
    model_id = Column(String(128), ForeignKey("models.id"), nullable=False)
    agent_id = Column(String(64), nullable=True)
    task_id = Column(String(36), nullable=True)
    success = Column(Boolean, nullable=False)
    latency_ms = Column(Float, nullable=True)
    error_type = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    tokens_used = Column(Integer, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    is_benchmark = Column(Boolean, default=False, nullable=False)

    model = relationship("Model", back_populates="observations")

    __table_args__ = (
        Index("ix_model_observations_model_timestamp", "model_id", "timestamp"),
        Index("ix_model_observations_agent_model", "agent_id", "model_id"),
    )


class ModelScore(Base):
    __tablename__ = "model_scores"

    model_id = Column(String(128), ForeignKey("models.id"), primary_key=True)
    agent_id = Column(String(64), primary_key=True)
    reliability_score = Column(Float, default=0.5, nullable=False)
    latency_score = Column(Float, default=0.5, nullable=False)
    confidence_score = Column(Float, default=0.0, nullable=False)
    composite_score = Column(Float, default=0.5, nullable=False)
    sample_size = Column(Integer, default=0, nullable=False)
    last_calculated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    model = relationship("Model", back_populates="scores")

    __table_args__ = (Index("ix_model_scores_composite", "composite_score"),)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    agent_id = Column(String(64), ForeignKey("agents.id"), nullable=False)
    description = Column(Text, nullable=False)
    priority = Column(Enum(TaskPriority), default=TaskPriority.NORMAL, nullable=False)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING, nullable=False)
    input_data = Column(SQLiteJSON, nullable=True)
    output_data = Column(SQLiteJSON, nullable=True)
    assigned_model = Column(String(128), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    project = relationship("Project", back_populates="tasks")
    dependencies = relationship(
        "TaskDependency",
        foreign_keys="TaskDependency.task_id",
        back_populates="task",
        cascade="all, delete-orphan",
    )
    dependents = relationship(
        "TaskDependency",
        foreign_keys="TaskDependency.depends_on_id",
        back_populates="depends_on",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_tasks_project_status", "project_id", "status"),
        Index("ix_tasks_agent_status", "agent_id", "status"),
    )


class TaskDependency(Base):
    __tablename__ = "task_dependencies"

    id = Column(String(36), primary_key=True)
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=False)
    depends_on_id = Column(String(36), ForeignKey("tasks.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    task = relationship("Task", foreign_keys=[task_id], back_populates="dependencies")
    depends_on = relationship("Task", foreign_keys=[depends_on_id], back_populates="dependents")

    __table_args__ = (
        UniqueConstraint("task_id", "depends_on_id", name="uq_task_dependency"),
        Index("ix_task_dependencies_depends_on", "depends_on_id"),
    )


class Event(Base):
    __tablename__ = "events"

    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    event_type = Column(Enum(EventType), nullable=False)
    payload = Column(SQLiteJSON, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="events")

    __table_args__ = (
        Index("ix_events_project_timestamp", "project_id", "timestamp"),
        Index("ix_events_type", "event_type"),
    )


class ProjectMemory(Base):
    __tablename__ = "project_memory"

    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    key = Column(String(255), nullable=False)
    value = Column(SQLiteJSON, nullable=False)
    category = Column(String(64), nullable=True)
    importance = Column(Integer, default=50, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="memory")

    __table_args__ = (
        UniqueConstraint("project_id", "key", name="uq_project_memory_key"),
        Index("ix_project_memory_category", "project_id", "category"),
    )


class AgentMemory(Base):
    __tablename__ = "agent_memory"

    id = Column(String(36), primary_key=True)
    agent_id = Column(String(64), ForeignKey("agents.id"), nullable=False)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    key = Column(String(255), nullable=False)
    value = Column(SQLiteJSON, nullable=False)
    category = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    agent = relationship("Agent", back_populates="memories")

    __table_args__ = (
        UniqueConstraint("agent_id", "project_id", "key", name="uq_agent_memory_key"),
        Index("ix_agent_memory_agent_project", "agent_id", "project_id"),
    )


class Artifact(Base):
    __tablename__ = "artifacts"

    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=True)
    name = Column(String(255), nullable=False)
    type = Column(String(64), nullable=False)
    path = Column(String(512), nullable=False)
    content = Column(Text, nullable=True)
    metadata = Column(SQLiteJSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="artifacts")

    __table_args__ = (Index("ix_artifacts_project_type", "project_id", "type"),)


class Checkpoint(Base):
    __tablename__ = "checkpoints"

    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    name = Column(String(255), nullable=False)
    state = Column(SQLiteJSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (Index("ix_checkpoints_project", "project_id"),)