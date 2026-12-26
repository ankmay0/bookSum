from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.modules.jobs.models import Job
from app.shared.enums import JobStatus

SILENT = timedelta(minutes=3)  # a running job reports every minute, so a silent one has lost its worker
WAITING = timedelta(minutes=30)  # a job that waits this long may have lost its message


class JobRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, job: Job) -> None:
        self.session.add(job)
        self.session.flush()

    def get(self, job_id: UUID) -> Job | None:
        return self.session.get(Job, job_id)

    def latest(self, book_ids: Sequence[UUID]) -> Sequence[Job]:
        """The newest job of every book."""
        newest = select(Job).where(Job.book_id.in_(book_ids)).ext(distinct_on(Job.book_id))
        return self.session.scalars(newest.order_by(Job.book_id, Job.created_at.desc())).all()

    def claim(self, job_id: UUID) -> Job | None:
        """Only one worker gets the job, however often its message arrives."""
        change = (
            update(Job)
            .where(Job.id == job_id, or_(Job.status == JobStatus.QUEUED, self._lost()))
            .values(status=JobStatus.RUNNING, error=None)
        )
        return self.session.scalars(change.returning(Job)).one_or_none()

    def change(self, job_id: UUID, **values: str | None) -> None:
        self.session.execute(update(Job).where(Job.id == job_id).values(**values))

    def still_running(self, job_id: UUID) -> None:
        running = update(Job).where(Job.id == job_id, Job.status == JobStatus.RUNNING)
        self.session.execute(running.values(updated_at=func.now()))

    def _lost(self) -> ColumnElement[bool]:
        return and_(Job.status == JobStatus.RUNNING, Job.updated_at < func.now() - SILENT)

    def requeue_silent(self) -> Sequence[UUID]:
        waiting = and_(Job.status == JobStatus.QUEUED, Job.updated_at < func.now() - WAITING)
        change = update(Job).where(or_(waiting, self._lost()))
        return self.session.scalars(change.values(status=JobStatus.QUEUED).returning(Job.id)).all()

    def count_by_status(self) -> dict[str, int]:
        return {
            status: count
            for status, count in self.session.execute(select(Job.status, func.count()).group_by(Job.status))
        }
