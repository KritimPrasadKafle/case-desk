from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"  # development | test | production
    database_url: str = "postgresql+asyncpg://casedesk:casedesk@localhost:5432/casedesk"

    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_expires_minutes: int = 480
    allow_registration: bool = True

    storage_backend: str = "local"  # local | s3
    storage_dir: str = "./var/storage"
    s3_endpoint_url: str | None = None
    s3_bucket: str = "casedesk"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None

    queue_backend: str = "memory"  # memory | rabbitmq
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    document_queue: str = "documents.uploaded"

    max_upload_mb: int = 15

    def validate_for_runtime(self) -> None:
        if self.env == "production" and self.jwt_secret == DEFAULT_JWT_SECRET:
            raise RuntimeError("JWT_SECRET must be set in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
