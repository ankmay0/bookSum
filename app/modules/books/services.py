import hashlib
import re
from collections.abc import Callable, Sequence
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.books.mappers import to_hit
from app.modules.books.models import Book, Figure, OutboxEvent, Passage, Summary
from app.modules.books.parsing import Figure as ParsedFigure
from app.modules.books.parsing import PassageText
from app.modules.books.repository import BookRepository
from app.modules.books.schemas import BookOut, FigureOut, Hit, JobStarted, PassageOut, SummaryOut
from app.modules.books.validators import MIME, check_file, extension, file_name, shelf_name, title_of
from app.modules.books.vectors import VectorIndex
from app.modules.jobs.schemas import JobOut
from app.modules.jobs.services import JobService
from app.providers.storage import Storage
from app.shared.enums import JobKind, OutboxKind


def started(job: JobOut) -> JobStarted:
    return JobStarted(book_id=job.book_id, job_id=job.id, status_url=f"/api/v1/jobs/{job.id}")


class BookService:
    """A reader's books: adding, moving and removing them. Another reader's book does not exist here."""

    def __init__(self, session: Session, storage: Callable[[], Storage], enqueue: Callable[[UUID], None]) -> None:
        self.session, self.storage, self.enqueue = session, storage, enqueue
        self.books, self.jobs = BookRepository(session), JobService(session)

    def get(self, owner_id: UUID, book_id: UUID) -> BookOut:
        return BookOut.model_validate(self._own(owner_id, book_id))

    def list_page(self, owner_id: UUID, limit: int, offset: int) -> tuple[list[BookOut], int]:
        rows, total = self.books.list_page(owner_id, limit, offset)
        return [BookOut.model_validate(row) for row in rows], total

    def list_ready(self, owner_id: UUID, book_id: UUID | None = None, shelf: str | None = None) -> list[BookOut]:
        """The books a question can be asked about."""
        return [BookOut.model_validate(row) for row in self.books.list_ready(owner_id, book_id, shelf)]

    def add(self, owner_id: UUID, raw_name: str | None, shelf: str | None, data: bytes) -> JobStarted:
        """Store the file and start reading it. Sending the same file again returns the work that is there already."""
        name = file_name(raw_name)
        check_file(name, data)
        file_hash = hashlib.sha256(data).hexdigest()
        if known := self.books.by_hash(owner_id, file_hash):
            return self._again(known)
        book = Book(
            id=uuid4(),
            owner_id=owner_id,
            file_hash=file_hash,
            filename=name,
            title=title_of(name),
            shelf=shelf_name(shelf),
        )
        book.storage_key = f"books/{book.id}/original.{extension(name)}"
        self.storage().save(book.storage_key, data, MIME.get(extension(name), "text/plain"))
        try:
            self.books.add(book)
            job = self.jobs.create(owner_id, book.id, JobKind.BUILD)
            self.session.commit()
        except IntegrityError:  # the same file arrived twice at the same moment
            self.session.rollback()
            self.storage().delete_folder(f"books/{book.id}/")
            if known := self.books.by_hash(owner_id, file_hash):
                return self._again(known)
            raise
        self.enqueue(job.id)
        return started(job)

    def start_job(self, owner_id: UUID, book_id: UUID) -> JobStarted:
        """Try again after a failure. What is ready stays."""
        return self._again(self._own(owner_id, book_id), even_when_done=True)

    def move(self, owner_id: UUID, book_id: UUID, shelf: str) -> BookOut:
        book = self._own(owner_id, book_id)
        book.shelf = shelf_name(shelf)
        self.session.commit()
        return BookOut.model_validate(book)

    def remove(self, owner_id: UUID, book_id: UUID) -> None:
        """The rows go now; the outbox then clears Qdrant and the stored files."""
        self.books.delete(self._own(owner_id, book_id))
        self.books.add(OutboxEvent(kind=OutboxKind.DELETE, book_id=book_id))
        self.session.commit()

    def figure(self, owner_id: UUID, figure_id: UUID) -> tuple[bytes, str]:
        figure = self.books.figure_of(owner_id, figure_id)
        if figure is None:
            raise NotFoundError("This figure is not in the library.")
        return self.storage().load(figure.storage_key), figure.mime

    def original(self, owner_id: UUID, book_id: UUID) -> tuple[str, bytes]:
        """The uploaded file and its name."""
        book = self._own(owner_id, book_id)
        if not book.storage_key:
            raise ConflictError("The original file was not kept. Remove the book and add it again.")
        return book.filename, self.storage().load(book.storage_key)

    def finish(self, job: JobOut, unit: str, pages: int, seconds: float) -> UUID:
        """The book is ready to be asked, and its cards are next."""
        self.books.set_details(job.book_id, unit=unit, pages=pages, seconds=seconds, ready=True)
        self.jobs.finish(job.id)
        cards = self.jobs.create(job.owner_id, job.book_id, JobKind.CARDS)
        self.session.commit()
        self.enqueue(cards.id)
        return cards.id

    def _own(self, owner_id: UUID, book_id: UUID) -> Book:
        book = self.books.get(book_id)
        if book is None or book.owner_id != owner_id:
            raise NotFoundError("This book is not in the library.")
        return book

    def _again(self, book: Book, even_when_done: bool = False) -> JobStarted:
        last = self.jobs.latest([book.id]).get(book.id)
        if last and (last.active or (last.error is None and not even_when_done)):
            return started(last)
        try:
            job = self.jobs.create(book.owner_id, book.id, JobKind.CARDS if book.ready else JobKind.BUILD)
            self.session.commit()
        except IntegrityError as exc:  # two clicks at the same moment
            raise ConflictError("The work on this book has just started.") from exc
        self.enqueue(job.id)
        return started(job)


class ContentService:
    """The texts of the books: saving them, reading them in order, and searching them."""

    def __init__(self, session: Session, storage: Callable[[], Storage], vectors: Callable[[], VectorIndex]) -> None:
        self.session, self.storage, self.vectors = session, storage, vectors
        self.books = BookRepository(session)

    # ---- Saving ----

    def clear(self, book_id: UUID) -> None:
        """Remove what an earlier, cut-off attempt left behind."""
        self.storage().delete_folder(f"books/{book_id}/figures/")
        self.books.delete_texts(book_id)
        self.session.commit()

    def save_summaries(self, book_id: UUID, summaries: Sequence[SummaryOut]) -> None:
        rows = [Summary(position=i, **{**s.model_dump(), "book_id": book_id}) for i, s in enumerate(summaries, 1)]
        self.books.add_texts(rows)
        self.books.add(OutboxEvent(kind=OutboxKind.SUMMARIES, book_id=book_id))
        self.session.commit()

    def save_passages(self, book_id: UUID, passages: Sequence[PassageText], figures: Sequence[ParsedFigure]) -> None:
        rows: list[Passage | Figure] = [Passage(book_id=book_id, position=i, **p) for i, p in enumerate(passages, 1)]
        for figure in figures:
            place = {
                "page": figure["page"],
                "offset": figure["offset"],
                "caption": figure["caption"],
                "mime": figure["mime"],
            }
            key = f"books/{book_id}/figures/{(figure_id := uuid4())}"
            self.storage().save(key, figure["data"], figure["mime"])
            rows.append(Figure(id=figure_id, book_id=book_id, storage_key=key, **place))
        self.books.add_texts(rows)
        self.books.add(OutboxEvent(kind=OutboxKind.PASSAGES, book_id=book_id))
        self.session.commit()

    # ---- Reading ----

    def contents(self, book_ids: Sequence[UUID]) -> list[SummaryOut]:
        """The contents list of the chosen books: each book, then its chapters."""
        return [SummaryOut.model_validate(row) for row in self.books.summaries(book_ids)]

    def passages(self, book_id: UUID, first: int = 0, last: int | None = None) -> list[PassageOut]:
        return [PassageOut.model_validate(row) for row in self.books.passages(book_id, first, last)]

    def figures(self, book_id: UUID) -> list[FigureOut]:
        return [FigureOut.model_validate(row) for row in self.books.figures(book_id)]

    # ---- Searching ----

    def search_meaning(
        self,
        text: str,
        kind: Literal["summary", "original"],
        count: int,
        owner_id: UUID,
        books: Sequence[UUID],
        parts: Sequence[SummaryOut] = (),
    ) -> list[Hit]:
        ids = self.vectors().search(text, kind, count, owner_id, books, parts)
        return [to_hit(row) for row in self.books.by_ids(Summary if kind == "summary" else Passage, ids)]

    def search_quote(self, quote: str, count: int, books: Sequence[UUID]) -> list[Hit]:
        return [to_hit(row) for row in self.books.by_quote(only_words(quote), count, books)]

    def search_words(self, words: str, books: Sequence[UUID], parts: Sequence[SummaryOut] = ()) -> list[Hit]:
        """The best and the earliest passages with all the words, then the best with any of them."""
        words = only_words(words)
        found = [
            *self.books.by_words(words, 4, books, parts, "all"),
            *self.books.first_with_words(words, 2, books, parts),
            *self.books.by_words(words, 4, books, parts, "any"),
        ]
        return [to_hit(row) for row in found]

    def read_page(self, page: int, books: Sequence[UUID]) -> list[Hit]:
        return [to_hit(row) for row in self.books.by_page(page, books)]


def only_words(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text).strip()
