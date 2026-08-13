"""Test script to verify imports work."""

import sys
sys.path.insert(0, "/data/data/com.termux/files/home/nvidia-multi-agent-builder/src")

# Test config
from nvidia_multi_agent_builder.config import settings, configure_logging
print("✓ Config imports")

# Test core
from nvidia_multi_agent_builder.core import (
    MultiAgentBuilderError,
    Event,
    EventType,
    event_bus,
    Sandbox,
    create_sandbox,
)
print("✓ Core imports")

# Test DB
from nvidia_multi_agent_builder.db import Base, Project, Task, Agent
print("✓ DB imports")

# Test Models
from nvidia_multi_agent_builder.models import (
    NVIDIAProvider,
    OpenAICompatibleProvider,
    LocalProvider,
    provider_registry,
    ModelRouter,
    health_tracker,
    scoring_engine,
)
print("✓ Models imports")

# Test Agents
from nvidia_multi_agent_builder.agents import (
    PlannerAgent,
    ArchitectAgent,
    UIUXAgent,
    CreativeDirectorAgent,
    MotionDesignerAgent,
    FrontendAgent,
    BackendAgent,
    DatabaseAgent,
    SecurityAgent,
    PerformanceAgent,
    TestingAgent,
    IntegrationAgent,
    DebuggingAgent,
    SoundEngineerAgent,
    AccessibilityAgent,
    SEOAgent,
    DocumentationAgent,
    CodeReviewerAgent,
    agent_registry,
    register_all_agents,
)
print("✓ Agents imports")

# Test Orchestration
from nvidia_multi_agent_builder.orchestration import Orchestrator, TaskQueue, Scheduler
print("✓ Orchestration imports")

# Test Memory
from nvidia_multi_agent_builder.memory import get_project_memory, get_agent_memory
print("✓ Memory imports")

# Test API
from nvidia_multi_agent_builder.api import create_app
print("✓ API imports")

# Test CLI
from nvidia_multi_agent_builder import __version__
print(f"✓ Version: {__version__}")

print("\n✅ All imports successful!")
print(f"Version: {__version__}")