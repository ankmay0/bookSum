from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.jobs.models import Job
from app.modules.jobs.repository import JobRepository
from app.modules.jobs.schemas import JobOut
from app.shared.enums import JobKind, JobStatus


class JobService:
    def __init__(self, session: Session) -> None:
        self.session, self.jobs = session, JobRepository(session)

    def create(self, owner_id: UUID, book_id: UUID, kind: JobKind) -> JobOut:
        """Part of the caller's transaction: the caller commits, and only then sends the job to the queue."""
        job = Job(owner_id=owner_id, book_id=book_id, kind=kind)
        self.jobs.add(job)
        return JobOut.model_validate(job)

    def get(self, owner_id: UUID, job_id: UUID) -> JobOut:
        job = self.jobs.get(job_id)
        if job is None or job.owner_id != owner_id:
            raise NotFoundError("This job does not exist.")
        return JobOut.model_validate(job)

    def latest(self, book_ids: Sequence[UUID]) -> dict[UUID, JobOut]:
        return {job.book_id: JobOut.model_validate(job) for job in self.jobs.latest(book_ids)}

    def claim(self, job_id: UUID) -> JobOut | None:
        job = self.jobs.claim(job_id)
        self.session.commit()
        return JobOut.model_validate(job) if job else None

    def report(self, job_id: UUID, step: str) -> None:
        self._change(job_id, step=step)

    def still_running(self, job_id: UUID) -> None:
        self.jobs.still_running(job_id)
        self.session.commit()

    def finish(self, job_id: UUID) -> None:
        """Like create, part of the caller's transaction."""
        self.jobs.change(job_id, status=JobStatus.DONE, error=None)

    def wait_for_retry(self, job_id: UUID) -> None:
        self._change(job_id, status=JobStatus.QUEUED, step="Trying again soon")

    def fail(self, job_id: UUID, error: str) -> None:
        self._change(job_id, status=JobStatus.FAILED, error=error)

    def requeue_silent(self) -> Sequence[UUID]:
        found = self.jobs.requeue_silent()
        self.session.commit()
        return found

    def count_by_status(self) -> dict[str, int]:
        return self.jobs.count_by_status()

    def _change(self, job_id: UUID, **values: str | None) -> None:
        self.jobs.change(job_id, **values)
        self.session.commit()
