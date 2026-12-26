import time
from typing import Annotated

from fastapi import Depends

from app.databases.postgres import session_scope
from app.modules.ai.services import AIService
from app.modules.ai.tools.library import Library
from app.modules.auth.dependencies import CurrentUser
from app.modules.books.dependencies import get_book_service
from app.modules.jobs.schemas import JobOut
from app.modules.jobs.services import JobService
from app.shared.enums import JobKind


def get_ai_service(user: CurrentUser) -> AIService:
    return AIService(Library(user.id))


AI = Annotated[AIService, Depends(get_ai_service)]


def run_book_job(job: JobOut) -> None:
    """What the worker does for one job."""
    service, started = AIService(Library(job.owner_id)), time.monotonic()

    def report(step: str) -> None:
        with session_scope() as session:
            JobService(session).report(job.id, step)

    if job.kind == JobKind.BUILD:
        facts = service.build_book(job.book_id, report)
        with session_scope() as session:
            get_book_service(session).finish(job, facts.unit, facts.pages, round(time.monotonic() - started, 1))
    else:
        service.make_cards(job.book_id, report)
        with session_scope() as session:
            JobService(session).finish(job.id)
            session.commit()
