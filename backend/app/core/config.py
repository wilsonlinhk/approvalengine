from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Internal Approval Engine"
    debug: bool = False

    # Azure SQL (use sqlite+aiosqlite for local dev)
    database_url: str = "sqlite+aiosqlite:///./iae.db"

    # Azure AD (stub for MVP)
    azure_tenant_id: str = ""
    azure_client_id: str = ""
    azure_audience: str = ""
    auth_enabled: bool = False

    # Email (Azure Communication Services / SMTP)
    email_enabled: bool = False
    email_from: str = "noreply@example.com"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    # Scheduler
    reminder_hours: int = 48
    escalation_hours: int = 72

    cors_origins: str = "http://localhost:5173,http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
