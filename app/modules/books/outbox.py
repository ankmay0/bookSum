"""Bring Qdrant and the file storage in line with PostgreSQL, one saved event at a time."""

import logging
from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.books.models import OutboxEvent, Passage, Summary
from app.modules.books.repository import BookRepository
from app.modules.books.schemas import OutboxEventOut
from app.modules.books.vectors import VectorIndex
from app.providers.storage import Storage
from app.shared.enums import OutboxKind, OutboxStatus
from app.shared.schemas import Page

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 8  # the waits add up to about four hours
KEEP = timedelta(days=30)


class OutboxService:
    def __init__(self, session: Session, storage: Callable[[], Storage], vectors: Callable[[], VectorIndex]) -> None:
        self.session, self.storage, self.vectors = session, storage, vectors
        self.books = BookRepository(session)

    def process(self) -> int:
        """Handle every event that is due. Returns how many worked."""
        done = 0
        while event := self.books.next_event():
            event.attempts += 1
            try:
                with self.session.begin_nested():
                    self.books.lock_index(event.book_id)
                    self._handle(event)
                event.status, event.error = OutboxStatus.DONE, None
                done += 1
            except Exception as exc:  # whatever went wrong, the event stays and is tried again
                event.error = f"{type(exc).__name__}: {exc}"[:500]
                if event.attempts >= MAX_ATTEMPTS:
                    event.status = OutboxStatus.FAILED
                    log.critical(
                        "An outbox event failed for good", exc_info=exc, extra={"extra": {"event_id": str(event.id)}}
                    )
                else:
                    self.books.plan_retry(event, timedelta(minutes=2**event.attempts / 2))
                    log.warning(
                        "An outbox event will be tried again",
                        exc_info=exc,
                        extra={"extra": {"event_id": str(event.id)}},
                    )
            self.session.commit()
        self.books.forget_events(KEEP)
        self.session.commit()
        return done

    def _handle(self, event: OutboxEvent) -> None:
        if event.kind == OutboxKind.DELETE:
            self.vectors().delete(event.book_id)
            self.storage().delete_folder(f"books/{event.book_id}/")
            return
        book = self.books.get(event.book_id)
        if book is None:
            return  # removed meanwhile; its own event clears the rest
        rows: list[Summary | Passage]
        if event.kind == OutboxKind.SUMMARIES:
            rows = [*self.books.summaries([book.id], every_level=True)]
        else:
            rows = [*self.books.passages(book.id)]
        self.vectors().replace(
            book.owner_id, book.id, "summary" if event.kind == OutboxKind.SUMMARIES else "original", rows
        )

    # ---- For administrators ----

    def list_page(self, status: OutboxStatus, limit: int, offset: int) -> Page[OutboxEventOut]:
        rows, total = self.books.events(status, limit, offset)
        return Page(items=[OutboxEventOut.model_validate(row) for row in rows], total=total, limit=limit, offset=offset)

    def retry(self, event_id: UUID) -> OutboxEventOut:
        event = self.books.event(event_id)
        if event is None:
            raise NotFoundError("This event does not exist.")
        if event.status != OutboxStatus.FAILED:
            raise ConflictError("Only a failed event can be tried again.")
        event.status, event.attempts = OutboxStatus.WAITING, 0
        self.books.plan_retry(event, timedelta())
        self.session.commit()
        self.session.refresh(event)
        return OutboxEventOut.model_validate(event)

    def count_by_status(self) -> dict[str, int]:
        return self.books.count_events()
