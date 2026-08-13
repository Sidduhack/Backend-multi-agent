# NVIDIA Multi-Agent Builder

> A production-oriented AI Multi-Agent Development Platform with 18 specialist agents, intelligent model routing, and comprehensive observability.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
                        API Gateway (FastAPI)
                          │    │         │
                    REST API  WebSocket  Metrics
                          ▼    ▼         ▼
┌─────────────────────────────────────────────────────────────────┐
                      Orchestration Engine
                    ┌───────────────────────┐
                    │  Task Queue + Scheduler│
                    │  Event System (Pub/Sub)│
                    │  State Machine         │
                    └───────────┬────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌───────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Agent Registry │     │ Model Provider  │     │   Memory System  │
│  (18 Specialists)│     │   Abstraction   │     │  (Project/Agent) │
└───────┬─────────┘     └────────┬────────┘     └────────┬────────┘
        │                        │                       │
        ▼                        ▼                       ▼
┌───────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Planner      │     │  NVIDIA         │     │  SQLite + Vec   │
│  Architect    │     │  OpenAI Compat  │     │  Embeddings     │
│  UI/UX        │     │  Local (llama)  │     │  Vector Search  │
│  ... 15 more  │     │  Health Tracker │     │  Persistence    │
└───────────────┘     │  Adaptive Score │     └─────────────────┘
                      │  Auto Fallback  │
                      └─────────────────┘
```

## 18 Specialist Agents

| Category | Agents |
|----------|--------|
| **Planning & Architecture** | Planner, Architect |
| **Design & Creative** | UI/UX Designer, Creative Director, Motion Designer |
| **Engineering** | Frontend, Backend, Database, Security, Performance, Integration, Debugging |
| **Quality** | Testing, Code Reviewer, Documentation |
| **Specialized** | Sound Engineer, Accessibility, SEO |

## Key Features

- **Model Provider Abstraction**: NVIDIA (primary), OpenAI-compatible, Local models
- **Intelligent Routing**: Primary/fallback per agent with health-aware selection
- **Health Tracking**: HEALTHY / DEGRADED / COOLDOWN states with automatic recovery
- **Adaptive Scoring**: Confidence-weighted, recency-aware, agent-specific model scoring
- **Persistent Intelligence**: SQLite with vector embeddings for semantic memory
- **Task Orchestration**: Dependency-aware task queue with event-driven execution
- **Code Sandbox**: Docker-based isolated code execution
- **Realtime API**: REST + WebSocket for live updates
- **Production Observability**: Structured logging, OpenTelemetry, Prometheus metrics

## Quick Start

```bash
# Prerequisites: Python 3.11+, UV, Docker (for sandbox), Redis
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and setup
git clone https://github.com/nvidia/multi-agent-builder
cd multi-agent-builder

# Install dependencies
uv sync --all-extras

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Initialize database
uv run alembic upgrade head

# Start development server
uv run nvidia-multi-agent-builder serve

# Or with auto-reload
uv run nvidia-multi-agent-builder serve --reload
```

## Configuration

Configuration is layered (highest priority first):
1. Environment variables
2. `.env` file
3. `config/environments/{environment}.yaml`
4. `config/model_registry.yaml`
5. Code defaults

See [Configuration Guide](docs/guides/configuration.md) for details.

## Development

```bash
# Run tests
uv run pytest                    # All tests
uv run pytest -m unit           # Unit tests only
uv run pytest -m integration    # Integration tests
uv run pytest -m e2e            # End-to-end tests
uv run pytest --benchmark-only  # Performance benchmarks

# Code quality
uv run ruff check --fix src tests
uv run ruff format src tests
uv run mypy src

# Pre-commit
uv run pre-commit run --all-files

# Generate OpenAPI spec
uv run scripts/generate-openapi.sh
```

## Project Structure

```
src/nvidia_multi_agent_builder/
├── config/          # Configuration management
├── core/            # Core utilities (events, sandbox, exceptions)
├── db/              # Database models, migrations, repositories
├── models/          # Model provider abstraction, routing, health, scoring
├── agents/          # 18 specialist agent implementations
├── orchestration/   # Task queue, scheduler, state machine
├── memory/          # Project/agent memory with vector search
├── api/             # FastAPI routes, WebSocket, middleware
└── cli/             # Typer-based CLI commands
```

## Documentation

- [Architecture Overview](docs/architecture/overview.md)
- [Agent System](docs/architecture/agent-system.md)
- [Model Provider Abstraction](docs/architecture/model-provider-abstraction.md)
- [Orchestration](docs/architecture/orchestration.md)
- [Memory System](docs/architecture/memory-system.md)
- [Sandbox](docs/architecture/sandbox.md)
- [API Reference](docs/api/openapi.yaml)
- [Getting Started](docs/guides/getting-started.md)
- [Adding Agents](docs/guides/adding-agents.md)
- [Model Configuration](docs/guides/model-configuration.md)
- [Testing Guide](docs/guides/testing.md)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development workflow, coding standards, and PR process.

## License

Apache 2.0 - See [LICENSE](LICENSE) for details.# Backend-multi-agent
