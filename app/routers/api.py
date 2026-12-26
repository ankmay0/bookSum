"""Everything under /api/v1."""

from typing import Any

from fastapi import APIRouter

from app.modules.ai.router import router as ai
from app.modules.auth.router import router as auth
from app.modules.books.router import router as books
from app.modules.jobs.router import router as jobs
from app.modules.reader.router import router as reader
from app.shared.schemas import ErrorReply

ERRORS: dict[int | str, dict[str, Any]] = {status: {"model": ErrorReply} for status in (401, 403, 404, 422, 429, 503)}

router = APIRouter(prefix="/api/v1", responses=ERRORS)
for part in (auth, reader, books, jobs, ai):
    router.include_router(part)
