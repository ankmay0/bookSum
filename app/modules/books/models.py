from datetime import datetime
from uuid import UUID

from sqlalchemy import Computed, DateTime, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.databases.postgres import Base
from app.shared.enums import OutboxStatus

# the search configuration `book_text` (English word stems, no accents, no stop words) is made in the first migration
WORDS = "to_tsvector('book_text'::regconfig, regexp_replace(text, '[^[:alnum:]]+', ' ', 'g'))"


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (UniqueConstraint("owner_id", "file_hash"),)  # the same file is never stored twice

    owner_id: Mapped[UUID] = mapped_column(index=True)
    file_hash: Mapped[str]
    filename: Mapped[str]
    storage_key: Mapped[str | None]  # empty for books from the first version, which did not keep the file
    title: Mapped[str]
    shelf: Mapped[str]
    unit: Mapped[str] = mapped_column(default="Page")  # Page (PDF), Section (EPUB) or Part (plain text)
    pages: Mapped[int] = mapped_column(default=0)
    seconds: Mapped[float] = mapped_column(default=0)
    ready: Mapped[bool] = mapped_column(default=False)


class Summary(Base):
    __tablename__ = "summaries"
    __table_args__ = (UniqueConstraint("book_id", "position"),)

    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"))
    position: Mapped[int]
    level: Mapped[str]  # book, chapter or chunk
    chapter: Mapped[str]
    page: Mapped[int]
    last_page: Mapped[int]
    text: Mapped[str]


class Passage(Base):
    """A piece of the original text, up to 1,000 characters."""

    __tablename__ = "passages"
    __table_args__ = (
        UniqueConstraint("book_id", "position"),
        Index(None, "book_id", "page"),
        Index("ix_passages_words", "words", postgresql_using="gin"),
    )

    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"))
    position: Mapped[int]  # reading order, from 1
    page: Mapped[int]
    offset: Mapped[int]
    chapter: Mapped[str]
    section: Mapped[str]
    text: Mapped[str]
    words: Mapped[str] = mapped_column(TSVECTOR, Computed(WORDS, persisted=True), deferred=True)


class Figure(Base):
    __tablename__ = "figures"

    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    page: Mapped[int]
    offset: Mapped[int]
    caption: Mapped[str]
    mime: Mapped[str]
    storage_key: Mapped[str]


class OutboxEvent(Base):
    """Work for Qdrant and the file storage, saved in the same transaction as the change that caused it."""

    __tablename__ = "outbox_events"
    __table_args__ = (Index(None, "status", "next_try_at"),)

    kind: Mapped[str]
    book_id: Mapped[UUID]  # no foreign key: the event about a removed book outlives the book
    status: Mapped[str] = mapped_column(default=OutboxStatus.WAITING)
    attempts: Mapped[int] = mapped_column(default=0)
    next_try_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    error: Mapped[str | None]
