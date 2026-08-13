from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # NVIDIA API
    nvidia_api_key: str = Field(default="", alias="NVIDIA_API_KEY")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/nvidia_multi_agent.db",
        alias="DATABASE_URL",
    )
    model_health_database_path: str = Field(
        default="./data/model_health.db", alias="MODEL_HEALTH_DATABASE_PATH"
    )

    # Concurrency
    max_agent_concurrency: int = Field(default=5, alias="MAX_AGENT_CONCURRENCY")

    # Timeouts
    request_timeout: int = Field(default=120, alias="REQUEST_TIMEOUT")

    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # URLs
    frontend_url: str = Field(default="http://localhost:3000", alias="FRONTEND_URL")
    backend_url: str = Field(default="http://localhost:8000", alias="BACKEND_URL")

    # Security
    secret_key: str = Field(
        default="your-secret-key-change-in-production", alias="SECRET_KEY"
    )
    encryption_key: str = Field(
        default="your-32-byte-encryption-key-here", alias="ENCRYPTION_KEY"
    )

    # Sandbox
    sandbox_timeout: int = Field(default=300, alias="SANDBOX_TIMEOUT")
    sandbox_memory_limit_mb: int = Field(default=512, alias="SANDBOX_MEMORY_LIMIT_MB")
    sandbox_cpu_limit: float = Field(default=1.0, alias="SANDBOX_CPU_LIMIT")

    # Model routing
    default_primary_model: str = Field(
        default="nvidia/nemotron-3-ultra", alias="DEFAULT_PRIMARY_MODEL"
    )
    default_fallback_models: List[str] = Field(
        default=["nvidia/nemotron-3-ultra", "meta/llama-3.1-405b-instruct"],
        alias="DEFAULT_FALLBACK_MODELS",
    )

    # Sound
    enable_sound: bool = Field(default=True, alias="ENABLE_SOUND")
    sound_volume: float = Field(default=0.5, alias="SOUND_VOLUME")

    # Feature flags
    enable_realtime: bool = Field(default=True, alias="ENABLE_REALTIME")
    enable_sandbox: bool = Field(default=True, alias="ENABLE_SANDBOX")
    enable_human_approval: bool = Field(default=False, alias="ENABLE_HUMAN_APPROVAL")

    @property
    def data_dir(self) -> Path:
        return Path(self.database_url.replace("sqlite+aiosqlite:///", "")).parent

    @property
    def model_health_dir(self) -> Path:
        return Path(self.model_health_database_path).parent


@lru_cache
def get_settings() -> Settings:
    return Settings()