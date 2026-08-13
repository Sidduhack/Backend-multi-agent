from typing import Any, Dict, Optional


class NvidiaMultiAgentError(Exception):
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}


class ConfigurationError(NvidiaMultiAgentError):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "CONFIGURATION_ERROR", details)


class ProviderError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        provider: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "PROVIDER_ERROR", {"provider": provider, **(details or {})})
        self.provider = provider


class ModelError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        model: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "MODEL_ERROR", {"model": model, **(details or {})})
        self.model = model


class ModelTimeoutError(ModelError):
    def __init__(self, model: str, timeout: float, details: Optional[Dict[str, Any]] = None):
        super().__init__(f"Model {model} timed out after {timeout}s", model, details)


class ModelRateLimitError(ModelError):
    def __init__(self, model: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(f"Model {model} rate limited", model, details)


class ModelAuthenticationError(ModelError):
    def __init__(self, model: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(f"Model {model} authentication failed", model, details)


class ModelMalformedResponseError(ModelError):
    def __init__(self, model: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(f"Model {model} returned malformed response", model, details)


class AgentError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        agent_id: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "AGENT_ERROR", {"agent_id": agent_id, **(details or {})})
        self.agent_id = agent_id


class TaskError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        task_id: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "TASK_ERROR", {"task_id": task_id, **(details or {})})
        self.task_id = task_id


class TaskDependencyError(TaskError):
    def __init__(self, task_id: str, dependency_id: str):
        super().__init__(
            f"Task {task_id} depends on incomplete task {dependency_id}",
            task_id,
            {"dependency_id": dependency_id},
        )


class SandboxError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        command: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "SANDBOX_ERROR", {"command": command, **(details or {})})
        self.command = command


class SandboxTimeoutError(SandboxError):
    def __init__(self, command: str, timeout: float):
        super().__init__(f"Sandbox command timed out after {timeout}s", command)


class SecurityError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "SECURITY_ERROR", {"operation": operation, **(details or {})})
        self.operation = operation


class DatabaseError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "DATABASE_ERROR", {"operation": operation, **(details or {})})
        self.operation = operation


class ValidationError(NvidiaMultiAgentError):
    def __init__(
        self,
        message: str,
        field: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message, "VALIDATION_ERROR", {"field": field, **(details or {})})
        self.field = field