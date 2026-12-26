from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BookError, NotFoundError
from app.modules.books.schemas import BookOut, PassageOut
from app.modules.books.services import BookService, ContentService
from app.modules.jobs.schemas import JobOut
from app.modules.jobs.services import JobService
from app.modules.reader.models import Card
from app.modules.reader.repository import CardTotals, ReaderRepository
from app.modules.reader.schemas import (
    BookDetail,
    CardDetail,
    CardDraft,
    CardFigure,
    CardLine,
    ChapterSummary,
    LibraryBook,
    Making,
    OverviewOut,
    Progress,
    QuoteOfTheDay,
    SourcePart,
)
from app.shared.enums import JobStatus
from app.shared.schemas import Page

Status = Literal["building", "ready", "failed"]


def minutes(words: int) -> int:
    return max(1, int(words / 200 + 0.5))


def state_of(book: BookOut, job: JobOut | None) -> tuple[Status, Making | None]:
    making = None
    if job and job.active:
        making = Making(step=job.step)
    elif job and job.status == JobStatus.FAILED:
        making = Making(error=job.error)
    if book.ready:
        return "ready", making
    return ("failed" if making and making.error else "building"), making


class ReaderService:
    """What the reader sees: the library, a book's page, its cards and the reading progress."""

    def __init__(self, session: Session, books: BookService, contents: ContentService) -> None:
        self.session, self.books, self.contents = session, books, contents
        self.jobs, self.reader = JobService(session), ReaderRepository(session)

    # ---- Screens ----

    def library(self, owner_id: UUID, limit: int, offset: int) -> Page[LibraryBook]:
        books, total = self.books.list_page(owner_id, limit, offset)
        ids = [book.id for book in books]
        jobs, overviews, totals = self.jobs.latest(ids), self.reader.overviews(ids), self.reader.totals(ids)
        items = []
        for book in books:
            status, making = state_of(book, jobs.get(book.id))
            overview, count = overviews.get(book.id), totals.get(book.id, CardTotals(0, 0, 0))
            items.append(
                LibraryBook(
                    **book.model_dump(exclude={"ready", "owner_id"}),
                    status=status,
                    making=making,
                    author=overview.author if overview else "",
                    cards_ready=overview is not None,
                    cards=count.cards,
                    cards_done=count.done,
                    minutes=count.minutes,
                )
            )
        return Page(items=items, total=total, limit=limit, offset=offset)

    def book(self, owner_id: UUID, book_id: UUID) -> BookDetail:
        book = self.books.get(owner_id, book_id)
        status, making = state_of(book, self.jobs.latest([book_id]).get(book_id))
        lines = self.contents.contents([book_id])
        return BookDetail(
            **book.model_dump(exclude={"ready", "owner_id"}),
            status=status,
            making=making,
            summary=next((line.text for line in lines if line.level == "book"), ""),
            chapters=[ChapterSummary.model_validate(line) for line in lines if line.level == "chapter"],
            overview=self.overview(book_id),
            cards=self.card_lines(book_id),
        )

    def card(self, owner_id: UUID, book_id: UUID, number: int) -> CardDetail:
        self.books.get(owner_id, book_id)
        row = self.reader.card(book_id, number)
        if row is None:
            raise NotFoundError("This card is not ready.")
        source = self.contents.passages(book_id, row.first_position, row.last_position)
        return CardDetail(
            **CardDraft.model_validate(row, from_attributes=True).model_dump(),
            book_id=book_id,
            minutes=minutes(row.card_words),
            done=row.done,
            ticked=row.ticked,
            figures=self._figures(row, source),
            source=[SourcePart(page=part.page, text=part.text) for part in source],
        )

    def _figures(self, card: Card, source: list[PassageOut]) -> list[CardFigure]:
        """The book's own figures in this chapter, each with the § it belongs to."""
        places = [(part.page, part.offset) for part in source]
        following = self.contents.passages(card.book_id, card.last_position + 1, card.last_position + 1)
        end = (following[0].page, following[0].offset) if following else (2**31, 0)
        return [
            CardFigure(
                id=f.id,
                caption=f.caption,
                page=f.page,
                number=max(1, sum(place <= (f.page, f.offset) for place in places)),
            )
            for f in self.contents.figures(card.book_id)
            if places[0] <= (f.page, f.offset) < end
        ]

    def save_progress(self, owner_id: UUID, book_id: UUID, number: int, progress: Progress) -> None:
        self.books.get(owner_id, book_id)
        if not self.reader.save_progress(book_id, number, progress.done, sorted(set(progress.ticked))):
            raise NotFoundError("This card is not ready.")
        self.session.commit()

    def quote_of_the_day(self, owner_id: UUID, today: date | None = None) -> QuoteOfTheDay | None:
        card = self.reader.quote(owner_id, (today or datetime.now(UTC).date()).toordinal())
        if card is None:
            return None
        title, quote = self.books.get(owner_id, card.book_id).title, card.card["quote"]
        return QuoteOfTheDay(
            text=quote["text"],
            place=quote["number"],
            book_id=card.book_id,
            number=card.number,
            chapter=card.chapter,
            title=title,
        )

    # ---- Used while the cards are made ----

    def card_lines(self, book_id: UUID) -> list[CardLine]:
        return [
            CardLine(
                number=c.number,
                chapter=c.chapter,
                page=c.page,
                last_page=c.last_page,
                done=c.done,
                minutes=minutes(c.card_words),
            )
            for c in self.reader.cards(book_id)
        ]

    def drafts(self, book_id: UUID) -> list[CardDraft]:
        return [CardDraft.model_validate(row, from_attributes=True) for row in self.reader.cards(book_id)]

    def overview(self, book_id: UUID) -> OverviewOut | None:
        row = self.reader.overviews([book_id]).get(book_id)
        return OverviewOut.model_validate(row) if row else None

    def save_card(self, owner_id: UUID, book_id: UUID, draft: CardDraft) -> None:
        try:
            self.reader.save_card({**draft.model_dump(mode="json"), "book_id": book_id, "owner_id": owner_id})
            self.session.commit()
        except IntegrityError as exc:
            raise BookError("This book was removed.") from exc

    def save_overview(self, book_id: UUID, overview: OverviewOut) -> None:
        try:
            self.reader.save_overview({**overview.model_dump(), "book_id": book_id})
            self.session.commit()
        except IntegrityError as exc:
            raise BookError("This book was removed.") from exc
