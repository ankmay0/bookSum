"""The only place that reads and writes the tables of this module."""

from collections.abc import Iterable, Sequence
from datetime import timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, func, or_, select, text, true, update
from sqlalchemy.orm import Session

from app.modules.books.models import Book, Figure, OutboxEvent, Passage, Summary
from app.modules.books.schemas import SummaryOut
from app.shared.enums import OutboxStatus

# Rare words count more, and a short passage more than a long one with the same words.
WORD_SCORES = text("""
WITH query AS (SELECT DISTINCT unnest(tsvector_to_array(to_tsvector('book_text', :words))) AS word),
weights AS MATERIALIZED (
    SELECT to_tsquery('simple', word) AS word,
           ln(1 + (SELECT count(*) FROM passages WHERE book_id = ANY(:books))
                / (1.0 + (SELECT count(*) FROM passages p WHERE p.book_id = ANY(:books) AND p.words @@ to_tsquery('simple', word)))) AS weight
    FROM query)
SELECT p.id FROM passages p JOIN weights w ON p.words @@ w.word
WHERE p.book_id = ANY(:books) AND (NOT :all_words OR p.words @@ plainto_tsquery('book_text', :words))
  AND (:anywhere OR p.book_id = ANY(:whole_books) OR (p.book_id::text || p.chapter) = ANY(:chapters))
GROUP BY p.id, p.book_id, p.position
ORDER BY sum(w.weight * ts_rank(p.words, w.word, 1)) DESC, p.book_id, p.position LIMIT :count
""")


class BookRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, *rows: Book | OutboxEvent) -> None:
        self.session.add_all(rows)
        self.session.flush()

    def get(self, book_id: UUID) -> Book | None:
        return self.session.get(Book, book_id)

    def by_hash(self, owner_id: UUID, file_hash: str) -> Book | None:
        return self.session.scalars(
            select(Book).where(Book.owner_id == owner_id, Book.file_hash == file_hash)
        ).one_or_none()

    def list_page(self, owner_id: UUID, limit: int, offset: int) -> tuple[Sequence[Book], int]:
        mine = select(Book).where(Book.owner_id == owner_id)
        total = self.session.scalar(select(func.count()).select_from(mine.subquery())) or 0
        rows = mine.order_by(func.lower(Book.shelf), Book.created_at, Book.id).limit(limit).offset(offset)
        return self.session.scalars(rows).all(), total

    def list_ready(self, owner_id: UUID, book_id: UUID | None, shelf: str | None) -> Sequence[Book]:
        query = select(Book).where(Book.owner_id == owner_id, Book.ready)
        if book_id:
            query = query.where(Book.id == book_id)
        if shelf is not None:
            query = query.where(Book.shelf == shelf)
        return self.session.scalars(query.order_by(Book.created_at, Book.id)).all()

    def delete(self, book: Book) -> None:
        self.session.delete(book)

    def set_details(self, book_id: UUID, **values: str | float | bool) -> None:
        self.session.execute(update(Book).where(Book.id == book_id).values(**values))

    # ---- The texts of a book ----

    def add_texts(self, rows: Sequence[Summary | Passage | Figure]) -> None:
        self.session.add_all(rows)
        self.session.flush()

    def delete_texts(self, book_id: UUID) -> None:
        for table in (Summary, Passage, Figure):
            self.session.execute(delete(table).where(table.book_id == book_id))

    def summaries(self, book_ids: Sequence[UUID], every_level: bool = False) -> Sequence[Summary]:
        """Each book in the order it was added: the book itself, then its chapters."""
        query = select(Summary).join(Book).where(Summary.book_id.in_(book_ids))
        if not every_level:
            query = query.where(or_(Summary.level == "book", and_(Summary.level == "chapter", Summary.chapter != "")))
        return self.session.scalars(query.order_by(Book.created_at, Book.id, Summary.position)).all()

    def passages(self, book_id: UUID, first: int = 0, last: int | None = None) -> Sequence[Passage]:
        query = select(Passage).where(Passage.book_id == book_id, Passage.position >= first)
        if last is not None:
            query = query.where(Passage.position <= last)
        return self.session.scalars(query.order_by(Passage.position)).all()

    def figures(self, book_id: UUID) -> Sequence[Figure]:
        return self.session.scalars(
            select(Figure).where(Figure.book_id == book_id).order_by(Figure.page, Figure.offset, Figure.id)
        ).all()

    def figure_of(self, owner_id: UUID, figure_id: UUID) -> Figure | None:
        return self.session.scalars(
            select(Figure).join(Book).where(Figure.id == figure_id, Book.owner_id == owner_id)
        ).one_or_none()

    # ---- Searching. `parts` are lines of the contents list; empty means the whole selection ----

    def by_ids(self, table: type[Summary] | type[Passage], ids: Sequence[UUID]) -> list[Summary | Passage]:
        """In the order of the ids."""
        found: Iterable[Summary | Passage] = self.session.scalars(select(table).where(table.id.in_(ids)))
        rows = {row.id: row for row in found}
        return [rows[key] for key in ids if key in rows]

    def by_quote(self, quote: str, count: int, books: Sequence[UUID]) -> Sequence[Passage]:
        found = Passage.words.op("@@")(func.phraseto_tsquery("book_text", quote))
        return self._in_order(found, count, books, ())

    def by_words(
        self, words: str, count: int, books: Sequence[UUID], parts: Sequence[SummaryOut], need: Literal["all", "any"]
    ) -> list[Summary | Passage]:
        """The best passages with all the words, or with any of them."""
        found = self.session.scalars(
            WORD_SCORES,
            {
                "words": words,
                "books": list(books),
                "all_words": need == "all",
                "anywhere": not parts,
                "whole_books": [part.book_id for part in parts if part.level != "chapter"],
                "chapters": [f"{part.book_id}{part.chapter}" for part in parts if part.level == "chapter"],
                "count": count,
            },
        ).all()
        return self.by_ids(Passage, found)

    def first_with_words(
        self, words: str, count: int, books: Sequence[UUID], parts: Sequence[SummaryOut]
    ) -> Sequence[Passage]:
        return self._in_order(Passage.words.op("@@")(func.plainto_tsquery("book_text", words)), count, books, parts)

    def by_page(self, page: int, books: Sequence[UUID]) -> Sequence[Passage]:
        return self._in_order(Passage.page == page, 12, books, ())

    def _in_order(
        self, found: ColumnElement[bool], count: int, books: Sequence[UUID], parts: Sequence[SummaryOut]
    ) -> Sequence[Passage]:
        query = select(Passage).join(Book).where(found, Passage.book_id.in_(books))
        if parts:
            places = [
                and_(Passage.book_id == p.book_id, Passage.chapter == p.chapter if p.level == "chapter" else true())
                for p in parts
            ]
            query = query.where(or_(*places))
        return self.session.scalars(query.order_by(Book.created_at, Book.id, Passage.position).limit(count)).all()

    # ---- Outbox ----

    def next_event(self) -> OutboxEvent | None:
        """The oldest event that is due, locked for this worker."""
        due = select(OutboxEvent).where(
            OutboxEvent.status == OutboxStatus.WAITING, OutboxEvent.next_try_at <= func.now()
        )
        return self.session.scalars(
            due.order_by(OutboxEvent.created_at).limit(1).with_for_update(skip_locked=True)
        ).one_or_none()

    def lock_index(self, book_id: UUID) -> None:
        """Events of one book are handled one at a time. The lock ends with the transaction."""
        self.session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(book_id), 0))))

    def plan_retry(self, event: OutboxEvent, wait: timedelta) -> None:
        event.next_try_at = func.now() + wait

    def events(self, status: OutboxStatus, limit: int, offset: int) -> tuple[Sequence[OutboxEvent], int]:
        found = select(OutboxEvent).where(OutboxEvent.status == status)
        total = self.session.scalar(select(func.count()).select_from(found.subquery())) or 0
        return self.session.scalars(
            found.order_by(OutboxEvent.created_at.desc()).limit(limit).offset(offset)
        ).all(), total

    def event(self, event_id: UUID) -> OutboxEvent | None:
        return self.session.get(OutboxEvent, event_id)

    def count_events(self) -> dict[str, int]:
        rows = self.session.execute(select(OutboxEvent.status, func.count()).group_by(OutboxEvent.status))
        return {status: count for status, count in rows}

    def forget_events(self, older_than: timedelta) -> None:
        done = and_(OutboxEvent.status == OutboxStatus.DONE, OutboxEvent.updated_at < func.now() - older_than)
        self.session.execute(delete(OutboxEvent).where(done))
