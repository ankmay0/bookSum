"""bookSum: get a book's key ideas from short reader cards, go deeper where you like, and ask your books questions."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from prometheus_client import REGISTRY, start_http_server

from app.core.config import get_settings
from app.core.exceptions import register_error_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestMiddleware
from app.core.observability import setup_tracing
from app.providers.tracing import setup_langfuse
from app.routers import api, health
from app.routers.metrics import WorkCollector

STATIC = Path(__file__).parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging(settings.service_name)
    setup_langfuse()
    if settings.metrics_port:
        REGISTRY.register(WorkCollector())
        start_http_server(settings.metrics_port)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="bookSum",
        version="2.0.0",
        description=__doc__ or "",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    register_error_handlers(app)
    if settings.cors_origins:  # empty: the page and the API share one address
        app.add_middleware(
            CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"]
        )
    app.add_middleware(RequestMiddleware)
    app.include_router(health.router)
    app.include_router(api.router)
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="page")
    setup_tracing(settings.service_name, app)
    return app


app = create_app()
