from uuid import UUID

from fastapi import APIRouter

from app.modules.auth.dependencies import CurrentUser
from app.modules.reader.dependencies import Reader
from app.modules.reader.schemas import BookDetail, CardDetail, LibraryBook, Progress, QuoteOfTheDay
from app.shared.schemas import Limit, Offset, Page

router = APIRouter(tags=["reading"])


@router.get("/library")
def library(user: CurrentUser, reader: Reader, limit: Limit = 50, offset: Offset = 0) -> Page[LibraryBook]:
    """The reader's books, shelf by shelf, with their progress."""
    return reader.library(user.id, limit, offset)


@router.get("/quote-of-the-day")
def quote_of_the_day(user: CurrentUser, reader: Reader) -> QuoteOfTheDay | None:
    return reader.quote_of_the_day(user.id)


@router.get("/books/{book_id}")
def get_book(book_id: UUID, user: CurrentUser, reader: Reader) -> BookDetail:
    """One book: its overview, its cards and its longer summaries."""
    return reader.book(user.id, book_id)


@router.get("/books/{book_id}/cards/{number}")
def get_card(book_id: UUID, number: int, user: CurrentUser, reader: Reader) -> CardDetail:
    """One chapter at all three depths."""
    return reader.card(user.id, book_id, number)


@router.patch("/books/{book_id}/cards/{number}", status_code=204)
def save_progress(book_id: UUID, number: int, progress: Progress, user: CurrentUser, reader: Reader) -> None:
    """Whether the card is read, and which of its two actions are done (0 and 1)."""
    reader.save_progress(user.id, book_id, number, progress)
