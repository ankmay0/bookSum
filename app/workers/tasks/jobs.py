"""Reading a book and making its cards. Safe to run twice: a job is claimed first, and finished parts are kept."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Event, Thread
from uuid import UUID

from celery import Task
from celery.exceptions import SoftTimeLimitExceeded

from app.core.exceptions import AppError, UpstreamError
from app.databases.postgres import session_scope
from app.modules.ai.dependencies import run_book_job
from app.modules.jobs.services import JobService
from app.shared.enums import JobKind
from app.workers.celery_app import celery_app, enqueue_job

log = logging.getLogger(__name__)
DOING = {JobKind.BUILD: "reading this book", JobKind.CARDS: "making the cards"}


@contextmanager
def sign_of_life(job_id: UUID, every: float = 60) -> Iterator[None]:
    """Reports the job once a minute, also during a long model call. Without this it counts as lost."""
    done = Event()

    def report() -> None:
        while not done.wait(every):
            try:
                with session_scope() as session:
                    JobService(session).still_running(job_id)
            except Exception:
                log.exception("Could not report the job")

    Thread(target=report, daemon=True).start()
    try:
        yield
    finally:
        done.set()


@celery_app.task(name="run_job", bind=True, max_retries=3)
def run_job(self: Task, job_id: str) -> None:
    key = UUID(job_id)
    with session_scope() as session:
        job = JobService(session).claim(key)
    if job is None:
        return  # done, removed, or another worker has it
    try:
        with sign_of_life(key):
            run_book_job(job)
    except Exception as exc:
        log.exception("The job did not finish")
        with session_scope() as session:
            jobs = JobService(session)
            if isinstance(exc, UpstreamError) and self.request.retries < self.max_retries:
                jobs.wait_for_retry(key)
                raise self.retry(exc=exc, countdown=60 * 2**self.request.retries) from exc
            if isinstance(exc, SoftTimeLimitExceeded):
                error = f"{DOING[job.kind].capitalize()} took too long. Try again to go on."
            else:
                error = (
                    str(exc)
                    if isinstance(exc, AppError)
                    else f"Something went wrong while {DOING[job.kind]}. Please try again."
                )
            jobs.fail(key, error)


@celery_app.task(name="requeue_silent_jobs")
def requeue_silent_jobs() -> None:
    """Jobs that lost their message or their worker."""
    with session_scope() as session:
        found = JobService(session).requeue_silent()
    for job_id in found:
        enqueue_job(job_id)
