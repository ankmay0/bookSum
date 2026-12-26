from uuid import UUID

from sqlalchemy import ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.databases.postgres import Base
from app.shared.enums import JobStatus


class Job(Base):
    """One piece of background work for one book. A book never has two unfinished jobs."""

    __tablename__ = "jobs"
    __table_args__ = (
        Index(None, "status", "updated_at"),
        Index("uq_jobs_active", "book_id", unique=True, postgresql_where=text("status IN ('queued', 'running')")),
    )

    owner_id: Mapped[UUID]
    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str]
    status: Mapped[str] = mapped_column(default=JobStatus.QUEUED)
    step: Mapped[str] = mapped_column(default="Waiting for its turn")
    error: Mapped[str | None]
