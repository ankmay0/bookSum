"""Every setting in one typed place. Values come from the environment; `.env` is only for local development."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "local"
    service_name: str = "booksum-api"
    public_url: str = "http://localhost:7861"
    cors_origins: list[str] = []

    database_url: SecretStr = SecretStr("postgresql+psycopg://booksum:booksum@localhost:5432/booksum")
    cache_url: str = "redis://localhost:6379/0"
    broker_url: str = "redis://localhost:6380/0"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "library"
    embedding_cache: str | None = None

    s3_endpoint: str | None = None  # empty means AWS S3
    s3_bucket: str = "booksum"
    s3_region: str = "us-east-1"
    s3_access_key: str | None = None
    s3_secret_key: SecretStr | None = None

    keycloak_url: str = "http://localhost:7870"  # how this server reaches Keycloak
    keycloak_public_url: str = "http://localhost:7870"  # how the browser reaches it, and the issuer in tokens
    keycloak_realm: str = "booksum"
    keycloak_client: str = "booksum-web"
    keycloak_client_secret: SecretStr = SecretStr("")
    token_audience: str = "booksum-api"  # noqa: S105 (a name, not a secret)

    llm_url: str = "http://127.0.0.1:8000/v1/chat/completions"
    llm_model: str = "mlx-community/Qwen3.6-35B-A3B-4bit"
    llm_timeout: float = 900
    tokens_per_day: int = 5_000_000  # for each user; a long book takes about one million

    questions_per_minute: int = 30
    uploads_per_hour: int = 30
    sign_ins_per_minute: int = 20

    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str | None = None
    otlp_endpoint: str | None = None  # empty means no trace export
    metrics_port: int | None = None  # served inside the private network only


@lru_cache
def get_settings() -> Settings:
    return Settings()
