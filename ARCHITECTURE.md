# Architecture Document

## System Overview

The NVIDIA Multi-Agent Builder is a production-oriented AI orchestration platform that coordinates 18 specialist agents to transform user ideas into complete software projects. The system follows a microservices-inspired architecture with clear separation of concerns.

## Core Design Principles

### 1. Agent-Centric Architecture
Each agent is a first-class citizen with:
- Defined responsibilities and capabilities
- Structured input/output contracts
- Independent model routing configuration
- Dedicated memory space
- Observability hooks

### 2. Model Provider Abstraction
```
ModelProvider (interface)
    ├── NVIDIAProvider
    ├── OpenAICompatibleProvider
    ├── LocalProvider
    └── CustomProvider
```

Providers are swappable without changing agent code. The abstraction handles:
- Authentication
- Request/response formatting
- Streaming
- Error classification
- Latency measurement
- Usage tracking

### 3. Intelligent Model Routing
Each agent has a configured route with:
- Primary model (optimized for agent's specialty)
- Ordered fallback chain
- Health-aware selection
- Adaptive scoring based on historical performance

### 4. Event-Driven Orchestration
The orchestrator uses an event bus for:
- Loose coupling between components
- Audit trail
- Realtime updates via WebSocket
- Horizontal scalability

## Component Architecture

### Configuration Layer
```
Settings (Pydantic Settings v2)
    ├── Environment variables (highest priority)
    ├── .env file
    ├── config/environments/{env}.yaml
    ├── config/model_registry.yaml
    └── Code defaults (lowest priority)
```

### Database Layer
```
SQLAlchemy 2.0 (async)
    ├── Base (DeclarativeBase)
    ├── Models (Project, Agent, Task, Memory, Model, Health, Score, Observation, Event, Checkpoint)
    ├── Alembic (migrations)
    └── Repository pattern (data access)
```

### Core Services
```
EventBus          # Pub/sub messaging
Sandbox           # Code execution (Docker/Process/NoOp)
Exceptions        # Structured error hierarchy
Utilities         # Common helpers
```

### Model Intelligence Layer
```
ModelRegistry     # Model discovery and metadata
ModelRouter       # Primary/fallback selection
ModelHealth       # HEALTHY/DEGRADED/COOLDOWN tracking
ModelScoring      # Adaptive scoring per agent
ModelObservation  # Persistent performance history
```

### Agent System
```
BaseAgent (abstract)
    ├── PlannerAgent
    ├── ArchitectAgent
    ├── UIUXAgent
    ├── CreativeDirectorAgent
    ├── MotionDesignerAgent
    ├── FrontendAgent
    ├── BackendAgent
    ├── DatabaseAgent
    ├── SecurityAgent
    ├── PerformanceAgent
    ├── TestingAgent
    ├── IntegrationAgent
    ├── DebuggingAgent
    ├── SoundEngineerAgent
    ├── AccessibilityAgent
    ├── SEOAgent
    ├── DocumentationAgent
    └── CodeReviewerAgent
```

### Orchestration Layer
```
Orchestrator
    ├── TaskQueue (dependency resolution)
    ├── Scheduler (concurrency control)
    ├── StateMachine (task/project lifecycle)
    └── ExecutionService (agent + model coordination)
```

### Memory System
```
ProjectMemory     # Project-level context
AgentMemory       # Agent-specific context
VectorStore       # Semantic search (sqlite-vec)
```

### API Layer
```
FastAPI
    ├── REST endpoints
    ├── WebSocket (realtime)
    ├── Middleware (auth, logging, metrics)
    └── Dependencies (DI)
```

### CLI Layer
```
Typer
    ├── serve
    ├── init-db
    ├── migrate
    ├── upgrade/downgrade
    ├── config
    └── version
```

## Data Flow

### Project Creation Flow
```
POST /projects
    │
    ▼
Create Project (status=CREATED)
    │
    ▼
Emit PROJECT_CREATED event
    │
    ▼
Orchestrator creates initial tasks
    │
    ▼
Emit TASK_CREATED events
    │
    ▼
Scheduler picks up PENDING tasks
```

### Task Execution Flow
```
Task RUNNING
    │
    ▼
ExecutionService.select_model(agent_type)
    │
    ▼
ModelRouter.get_best_model(agent_type)
    │
    ▼
Provider.complete(prompt)
    │
    ▼
Record ModelObservation
    │
    ▼
Update ModelHealth + ModelScore
    │
    ▼
On failure: fallback to next model
    │
    ▼
Task COMPLETED/FAILED
    │
    ▼
Emit TASK_COMPLETED/TASK_FAILED
    │
    ▼
Check dependent tasks
```

### Model Selection Algorithm
```
For agent_type, get candidate models (primary + fallbacks)
    │
    ▼
Filter by: enabled, not in COOLDOWN, provider healthy
    │
    ▼
Score each candidate:
    total_score = 
        reliability_score * 0.40 +
        latency_score * 0.15 +
        confidence_score * 0.20 +
        recency_score * 0.10 +
        specialization_score * 0.10 +
        priority_score * 0.05
    │
    ▼
Select highest scoring model
    │
    ▼
On execution failure → record → fallback → retry
```

## Scoring System Details

### Reliability Score (40% weight)
- Based on success rate with Wilson confidence interval
- Minimum 10 samples for full confidence
- Decays with consecutive failures

### Latency Score (15% weight)
- Normalized against agent-type baseline
- Recent latency weighted 70%, historical 30%
- Outliers capped at 3σ

### Confidence Score (20% weight)
- Wilson score interval lower bound
- Increases with sample count
- Prevents over-trusting models with few successes

### Recency Score (10% weight)
- Exponential decay over 24-hour window
- Recent failures heavily penalized
- Recovers with sustained success

### Specialization Score (10% weight)
- Per-agent-type performance tracking
- Models learn which agents they excel at
- Independent of global performance

### Priority Score (5% weight)
- Configured route priority
- Allows manual override of automatic scoring

## Health State Machine

```
HEALTHY ──(3 consecutive failures)──► DEGRADED
    │                                      │
    │(success)                             │(2 consecutive successes)
    ▼                                      ▼
    └──────────(cooldown expires)──────► COOLDOWN
           (300s default)                      │
                                               │(health check passes)
                                               ▼
                                         HEALTHY
```

## Security Architecture

### Secrets Management
- API keys stored in environment variables only
- Never logged (structlog filters SecretStr)
- Never committed (.gitignore includes .env)
- Injected at runtime, not build time

### Sandbox Isolation
- Docker: Full filesystem/network isolation
- Process: Limited isolation (dev only)
- NoOp: Testing only
- Resource limits: CPU, memory, timeout

### Access Control
- JWT-based authentication (planned)
- Role-based permissions (planned)
- Project-level isolation
- Audit logging via EventLog

## Observability

### Structured Logging
- JSON format in production
- Console format in development
- Context variables: request_id, project_id, agent_id, task_id
- No PII or secrets

### Metrics (Prometheus)
- Request latency histograms
- Model success/failure counters
- Task duration summaries
- Queue depth gauges
- Fallback frequency counters

### Tracing (OpenTelemetry)
- Distributed trace context propagation
- Span per task execution
- Model provider calls as child spans
- Database queries instrumented

## Deployment Architecture

### Development
```
Local machine
    ├── UV environment
    ├── SQLite database
    ├── Redis (Docker)
    ├── Docker daemon (sandbox)
    └── Hot reload (uvicorn --reload)
```

### Production (Recommended)
```
Kubernetes Cluster
    ├── API Deployment (3+ replicas)
    ├── Celery Workers (auto-scaling)
    ├── Redis Cluster
    ├── PostgreSQL (replace SQLite)
    ├── Vector DB (Qdrant/Chroma)
    ├── Object Storage (S3/GCS)
    ├── Ingress Controller
    ├── Prometheus + Grafana
    └── Loki + Tempo
```

## Migration Path to PostgreSQL

1. Change DATABASE_URL to postgresql+asyncpg://
2. Run alembic upgrade head
3. Update pool settings for PostgreSQL
4. Add pgvector extension for embeddings
5. Migrate sqlite-vec data to pgvector

## Extensibility Points

### Adding New Agents
1. Create agent class extending BaseAgent
2. Register in agents/__init__.py
3. Add entry to config/model_registry.yaml
4. Create database migration for agent type enum
5. Add unit tests

### Adding Model Providers
1. Implement ModelProvider abstract class
2. Register in models/providers/registry.py
3. Add provider config to model_registry.yaml
4. Update health check for new provider

### Custom Scoring Factors
1. Extend ModelScore model
2. Modify scoring algorithm in models/scoring.py
3. Add configuration to model_registry.yaml

## Technology Stack Summary

| Layer | Technology | Version |
|-------|------------|---------|
| Language | Python | 3.11+ |
| Package Manager | UV | Latest |
| Web Framework | FastAPI | 0.110+ |
| Database | SQLite (dev) / PostgreSQL (prod) | - |
| ORM | SQLAlchemy | 2.0+ |
| Migrations | Alembic | 1.13+ |
| Async | asyncio | Built-in |
| Validation | Pydantic | 2.7+ |
| Settings | Pydantic Settings | 2.3+ |
| Logging | structlog | 24.1+ |
| Testing | pytest + pytest-asyncio | 8.2+ |
| Linting | Ruff | 0.5+ |
| Type Checking | MyPy | 1.10+ |
| CLI | Typer | 0.12+ |
| Serialization | orjson | 3.9+ |
| Observability | OpenTelemetry + Prometheus | Latest |