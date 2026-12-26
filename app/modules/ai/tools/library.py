"""One reader's library, as the graphs use it. The steps of a graph run side by side, so every call has its own session."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from app.databases.postgres import session_scope
from app.modules.books.dependencies import get_book_service, get_content_service, get_outbox_service
from app.modules.books.parsing import Figure, PassageText
from app.modules.books.schemas import BookOut, Hit, PassageOut, SummaryOut
from app.modules.books.services import ContentService
from app.modules.reader.schemas import CardDetail, CardDraft, OverviewOut
from app.modules.reader.services import ReaderService


class Library:
    def __init__(self, owner_id: UUID, sessions: Callable[[], AbstractContextManager[Session]] = session_scope) -> None:
        self.owner_id, self.sessions = owner_id, sessions

    @contextmanager
    def _contents(self) -> Iterator[ContentService]:
        with self.sessions() as session:
            yield get_content_service(session)

    @contextmanager
    def _reader(self) -> Iterator[ReaderService]:
        with self.sessions() as session:
            yield ReaderService(session, get_book_service(session), get_content_service(session))

    # ---- Reading ----

    def book(self, book_id: UUID) -> BookOut:
        with self.sessions() as session:
            return get_book_service(session).get(self.owner_id, book_id)

    def books(self, book_id: UUID | None = None, shelf: str | None = None) -> list[BookOut]:
        with self.sessions() as session:
            return get_book_service(session).list_ready(self.owner_id, book_id, shelf)

    def original(self, book_id: UUID) -> tuple[str, bytes]:
        with self.sessions() as session:
            return get_book_service(session).original(self.owner_id, book_id)

    def contents(self, book_ids: Sequence[UUID]) -> list[SummaryOut]:
        with self._contents() as contents:
            return contents.contents(book_ids)

    def passages(self, book_id: UUID) -> list[PassageOut]:
        with self._contents() as contents:
            return contents.passages(book_id)

    def card(self, book_id: UUID, number: int) -> CardDetail:
        with self._reader() as reader:
            return reader.card(self.owner_id, book_id, number)

    def cards(self, book_id: UUID) -> list[CardDraft]:
        with self._reader() as reader:
            return reader.drafts(book_id)

    # ---- Searching ----

    def search_meaning(
        self,
        text: str,
        kind: Literal["summary", "original"],
        count: int,
        books: Sequence[UUID],
        parts: Sequence[SummaryOut] = (),
    ) -> list[Hit]:
        with self._contents() as contents:
            return contents.search_meaning(text, kind, count, self.owner_id, books, parts)

    def search_quote(self, quote: str, count: int, books: Sequence[UUID]) -> list[Hit]:
        with self._contents() as contents:
            return contents.search_quote(quote, count, books)

    def search_words(self, words: str, books: Sequence[UUID], parts: Sequence[SummaryOut] = ()) -> list[Hit]:
        with self._contents() as contents:
            return contents.search_words(words, books, parts)

    def read_page(self, page: int, books: Sequence[UUID]) -> list[Hit]:
        with self._contents() as contents:
            return contents.read_page(page, books)

    # ---- Saving ----

    def clear(self, book_id: UUID) -> None:
        with self._contents() as contents:
            contents.clear(book_id)

    def save_summaries(self, book_id: UUID, summaries: Sequence[SummaryOut]) -> None:
        with self._contents() as contents:
            contents.save_summaries(book_id, summaries)

    def save_passages(self, book_id: UUID, passages: Sequence[PassageText], figures: Sequence[Figure]) -> None:
        with self._contents() as contents:
            contents.save_passages(book_id, passages, figures)

    def update_index(self) -> None:
        with self.sessions() as session:
            get_outbox_service(session).process()

    def save_card(self, book_id: UUID, draft: CardDraft) -> None:
        with self._reader() as reader:
            reader.save_card(self.owner_id, book_id, draft)

    def save_overview(self, book_id: UUID, overview: OverviewOut) -> None:
        with self._reader() as reader:
            reader.save_overview(book_id, overview)
