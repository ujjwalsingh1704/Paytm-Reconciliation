import re

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./backend/data/rupeetrace.db"
    migration_database_url: str = ""
    postgres_password: str = ""
    postgres_app_password: str = ""
    credential_encryption_key: str = ""
    jwt_secret: str = "dev-only-change-me"
    jwt_ttl_minutes: int = 60 * 12
    seed_demo: bool = True
    expose_dev_tokens: bool = True
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    anthropic_api_key: str = ""
    storage_dir: str = ""
    redis_url: str = "redis://localhost:6379/0"
    async_imports: bool = False
    max_upload_mb: int = 8
    app_env: str = "development"
    auto_create_schema: bool = True
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = Field(default=0.05, ge=0, le=1)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_sender: str = ""
    smtp_starttls: bool = True
    contact_recipient: str = ""
    public_app_url: str = "http://localhost:3000"

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.app_env.lower() == "production":
            problems = []
            if len(self.jwt_secret) < 32 or self.jwt_secret == "dev-only-change-me" or self.jwt_secret.startswith("replace-with"):
                problems.append("JWT_SECRET must be a unique secret of at least 32 characters")
            if self.expose_dev_tokens:
                problems.append("EXPOSE_DEV_TOKENS must be false")
            if self.seed_demo:
                problems.append("SEED_DEMO must be false")
            if self.auto_create_schema:
                problems.append("AUTO_CREATE_SCHEMA must be false; use Alembic migrations")
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                problems.append("DATABASE_URL must use PostgreSQL")
            if not self.migration_database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                problems.append("MIGRATION_DATABASE_URL must use PostgreSQL and a separate migration account")
            for label, secret in (("POSTGRES_PASSWORD", self.postgres_password), ("POSTGRES_APP_PASSWORD", self.postgres_app_password)):
                lowered = secret.lower()
                if len(secret) < 24 or any(marker in lowered for marker in ("replace", "change-me", "password", "example")):
                    problems.append(f"{label} must be a private secret of at least 24 characters")
            if not re.fullmatch(r"[A-Za-z0-9_-]{43}=", self.credential_encryption_key):
                problems.append("CREDENTIAL_ENCRYPTION_KEY must be a Fernet-compatible 32-byte key")
            if not self.async_imports:
                problems.append("ASYNC_IMPORTS must be true so the worker processes imports")
            if not self.redis_url.startswith(("redis://", "rediss://")) or "localhost" in self.redis_url or "127.0.0.1" in self.redis_url:
                problems.append("REDIS_URL must point to a reachable production Redis service")
            if not self.smtp_host or not self.smtp_sender:
                problems.append("SMTP_HOST and SMTP_SENDER are required for account emails")
            if not self.public_app_url.startswith("https://"):
                problems.append("PUBLIC_APP_URL must use HTTPS")
            if not self.cors_origin_list or any(not origin.startswith("https://") for origin in self.cors_origin_list):
                problems.append("CORS_ORIGINS must contain only the deployed HTTPS website origins")
            if problems:
                raise ValueError("Production configuration is incomplete: " + "; ".join(problems) + ".")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
