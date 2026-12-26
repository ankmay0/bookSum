"""Tests use their own databases (docker/test.yml), a stand-in for the model, and never Langfuse."""

import os

HOST = os.environ.get("TEST_HOST", "127.0.0.1")
os.environ.update(
    ENVIRONMENT="test",
    PUBLIC_URL="http://testserver",
    DATABASE_URL=f"postgresql+psycopg://booksum:test@{HOST}:55432/booksum",
    CACHE_URL=f"redis://{HOST}:56379/0",
    BROKER_URL=f"redis://{HOST}:56379/1",
    QDRANT_URL=f"http://{HOST}:56333",
    S3_ENDPOINT=f"http://{HOST}:58333",
    S3_ACCESS_KEY="test",
    S3_SECRET_KEY="test-secret",
    KEYCLOAK_URL="http://keycloak.invalid",
    KEYCLOAK_PUBLIC_URL="http://keycloak.invalid",
    LLM_URL="http://127.0.0.1:1/",
    LANGFUSE_PUBLIC_KEY="",
    LANGFUSE_SECRET_KEY="",
    LANGFUSE_TRACING_ENABLED="false",
    OTLP_ENDPOINT="",
)
