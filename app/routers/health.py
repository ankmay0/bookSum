"""Public on purpose: they say only whether bookSum works."""

import logging
from collections.abc import Callable

from fastapi import APIRouter, Response
from sqlalchemy import text

from app.databases.postgres import get_engine
from app.databases.qdrant import get_qdrant
from app.databases.redis import get_cache

log = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(response: Response) -> dict[str, str]:
    """503 when a database does not answer."""
    checks: dict[str, Callable[[], object]] = {
        "postgres": check_postgres,
        "redis": get_cache().ping,
        "qdrant": get_qdrant,
    }
    result = {}
    for name, check in checks.items():
        try:
            check()
            result[name] = "ok"
        except Exception:
            log.exception("%s is not ready", name)
            result[name], response.status_code = "down", 503
    return result


def check_postgres() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
