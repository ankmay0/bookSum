from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Response, UploadFile

from app.core.config import get_settings
from app.databases.redis import limit_rate
from app.modules.auth.dependencies import AdminUser, CurrentUser
from app.modules.books.dependencies import Books, Outbox
from app.modules.books.schemas import BookOut, JobStarted, MoveBook, OutboxEventOut
from app.shared.enums import OutboxStatus
from app.shared.schemas import Limit, Offset, Page

router = APIRouter(tags=["books"])


@router.post("/books", status_code=202)
def add_book(
    user: CurrentUser,
    books: Books,
    file: Annotated[UploadFile, File()],
    shelf: Annotated[str, Form(max_length=200)] = "",
) -> JobStarted:
    """Add a PDF, EPUB, TXT or Markdown book of up to 25 MB. The same file is never read twice."""
    limit_rate("uploads", str(user.id), get_settings().uploads_per_hour, 3600)
    return books.add(user.id, file.filename, shelf, file.file.read())


@router.patch("/books/{book_id}")
def move_book(book_id: UUID, change: MoveBook, user: CurrentUser, books: Books) -> BookOut:
    """Put the book on another shelf."""
    return books.move(user.id, book_id, change.shelf)


@router.delete("/books/{book_id}", status_code=204)
def remove_book(book_id: UUID, user: CurrentUser, books: Books) -> None:
    """Remove the book and everything made from it."""
    books.remove(user.id, book_id)


@router.post("/books/{book_id}/jobs", status_code=202)
def try_again(book_id: UUID, user: CurrentUser, books: Books) -> JobStarted:
    """Go on after a failure. Returns the running job when there is one."""
    limit_rate("uploads", str(user.id), get_settings().uploads_per_hour, 3600)
    return books.start_job(user.id, book_id)


@router.get("/figures/{figure_id}", response_class=Response)
def get_figure(figure_id: UUID, user: CurrentUser, books: Books) -> Response:
    """A picture from one of the reader's books."""
    data, mime = books.figure(user.id, figure_id)
    return Response(data, media_type=mime, headers={"Cache-Control": "private, max-age=86400"})


@router.get("/outbox-events", tags=["administration"])
def list_outbox_events(
    _: AdminUser, outbox: Outbox, status: OutboxStatus = OutboxStatus.FAILED, limit: Limit = 50, offset: Offset = 0
) -> Page[OutboxEventOut]:
    """Search-index updates that failed for good. Administrators only."""
    return outbox.list_page(status, limit, offset)


@router.post("/outbox-events/{event_id}/retry", tags=["administration"])
def retry_outbox_event(event_id: UUID, _: AdminUser, outbox: Outbox) -> OutboxEventOut:
    """Try a failed update again. Administrators only."""
    return outbox.retry(event_id)
