from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.shared.enums import OutboxKind, OutboxStatus
from app.shared.schemas import Schema

Shelf = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class BookOut(Schema):
    id: UUID
    owner_id: UUID
    title: str
    shelf: str
    unit: str
    pages: int
    ready: bool


class MoveBook(BaseModel):
    shelf: Shelf


class JobStarted(BaseModel):
    """202: the work goes on in the background."""

    book_id: UUID
    job_id: UUID
    status_url: str


class SummaryOut(Schema):
    """A line of the contents list: the whole book or one chapter, with its summary."""

    book_id: UUID
    level: str
    chapter: str
    page: int
    last_page: int
    text: str


class PassageOut(Schema):
    book_id: UUID
    position: int
    page: int
    offset: int
    chapter: str
    section: str
    text: str


class FigureOut(Schema):
    id: UUID
    page: int
    offset: int
    caption: str


class Hit(BaseModel):
    """One text a search found."""

    kind: Literal["summary", "original"]
    book_id: UUID
    chapter: str
    page: int
    last_page: int
    text: str
    number: int | None = None  # its § number, when a whole chapter was read


class OutboxEventOut(Schema):
    id: UUID
    kind: OutboxKind
    book_id: UUID
    status: OutboxStatus
    attempts: int
    next_try_at: datetime
    error: str | None
