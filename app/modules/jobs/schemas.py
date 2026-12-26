from datetime import datetime
from uuid import UUID

from app.shared.enums import JobKind, JobStatus
from app.shared.schemas import Schema


class JobOut(Schema):
    id: UUID
    owner_id: UUID
    book_id: UUID
    kind: JobKind
    status: JobStatus
    step: str
    error: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def active(self) -> bool:
        return self.status in (JobStatus.QUEUED, JobStatus.RUNNING)
