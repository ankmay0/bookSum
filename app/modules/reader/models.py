from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Integer, String

from app.databases.postgres import Base


class Card(Base):
    """One chapter: the reader card, the condensed text, which passages it came from, and the reader's progress."""

    __tablename__ = "cards"
    __table_args__ = (UniqueConstraint("book_id", "number"),)

    owner_id: Mapped[UUID] = mapped_column(index=True)
    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"))
    number: Mapped[int]
    chapter: Mapped[str]
    first_position: Mapped[int]
    last_position: Mapped[int]
    page: Mapped[int]
    last_page: Mapped[int]
    card: Mapped[dict[str, Any]] = mapped_column(JSONB)
    condensed: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    card_words: Mapped[int]
    condensed_words: Mapped[int]
    source_words: Mapped[int]
    done: Mapped[bool] = mapped_column(default=False)
    ticked: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)


class Overview(Base):
    """The whole book in one paragraph. Saved last: a book has all its cards once this row exists."""

    __tablename__ = "overviews"

    book_id: Mapped[UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), unique=True)
    author: Mapped[str]
    paragraph: Mapped[str]
    ideas: Mapped[list[str]] = mapped_column(ARRAY(String))
