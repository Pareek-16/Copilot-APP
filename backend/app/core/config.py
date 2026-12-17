"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Environment-driven settings for UPI Spend Copilot."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "UPI Spend Copilot API"
    app_version: str = "1.0.0"
    environment: str = "development"

    # Supabase
    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_anon_key: str = Field(default="", alias="SUPABASE_ANON_KEY")
    supabase_service_role_key: str = Field(default="", alias="SUPABASE_SERVICE_ROLE_KEY")
    supabase_jwt_secret: str = Field(default="", alias="SUPABASE_JWT_SECRET")

    # LLM Providers
    llm_provider: Literal["auto", "nvidia", "groq"] = Field(default="auto", alias="LLM_PROVIDER")
    nvidia_api_key: str = Field(default="", alias="NVIDIA_API_KEY")
    nvidia_model: str = Field(default="meta/llama-3.3-70b-instruct", alias="NVIDIA_MODEL")
    nvidia_base_url: str = Field(default="https://integrate.api.nvidia.com/v1", alias="NVIDIA_BASE_URL")

    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_model: str = Field(default="llama-3.3-70b-versatile", alias="GROQ_MODEL")
    groq_base_url: str = Field(default="https://api.groq.com/openai/v1", alias="GROQ_BASE_URL")

    # Security & storage
    local_jwt_secret: str = Field(
        default="upi-spend-copilot-local-dev-secret-key-2026",
        alias="LOCAL_JWT_SECRET",
    )
    allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="ALLOWED_ORIGINS",
    )
    local_db_path: str = Field(default="data/upi_copilot.db", alias="LOCAL_DB_PATH")
    rate_limit_per_minute: int = Field(default=120, alias="RATE_LIMIT_PER_MINUTE")
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB CSV cap

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_service_role_key.strip())

    @property
    def active_llm_provider(self) -> str:
        if self.llm_provider == "nvidia" and self.nvidia_api_key.strip():
            return "nvidia"
        if self.llm_provider == "groq" and self.groq_api_key.strip():
            return "groq"
        if self.llm_provider == "auto":
            if self.nvidia_api_key.strip():
                return "nvidia"
            if self.groq_api_key.strip():
                return "groq"
        return "deterministic_fallback"

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.local_db_path)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
