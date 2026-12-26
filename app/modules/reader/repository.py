from collections.abc import Sequence
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.reader.models import Card, Overview

MINUTES = func.greatest(1, func.round(Card.card_words / 200.0))  # reading time at 200 words a minute


class CardTotals(NamedTuple):
    cards: int
    done: int
    minutes: int


class ReaderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save_card(self, values: dict[str, Any]) -> None:
        row = insert(Card).values(**values)
        self.session.execute(row.on_conflict_do_update(index_elements=["book_id", "number"], set_=values))

    def save_overview(self, values: dict[str, Any]) -> None:
        row = insert(Overview).values(**values)
        self.session.execute(row.on_conflict_do_update(index_elements=["book_id"], set_=values))

    def card(self, book_id: UUID, number: int) -> Card | None:
        return self.session.scalars(select(Card).where(Card.book_id == book_id, Card.number == number)).one_or_none()

    def cards(self, book_id: UUID) -> Sequence[Card]:
        return self.session.scalars(select(Card).where(Card.book_id == book_id).order_by(Card.number)).all()

    def overviews(self, book_ids: Sequence[UUID]) -> dict[UUID, Overview]:
        return {
            row.book_id: row for row in self.session.scalars(select(Overview).where(Overview.book_id.in_(book_ids)))
        }

    def totals(self, book_ids: Sequence[UUID]) -> dict[UUID, CardTotals]:
        done = func.count().filter(Card.done)
        query = (
            select(Card.book_id, func.count(), done, func.sum(MINUTES))
            .where(Card.book_id.in_(book_ids))
            .group_by(Card.book_id)
        )
        return {
            book: CardTotals(cards, read, int(minutes)) for book, cards, read, minutes in self.session.execute(query)
        }

    def save_progress(self, book_id: UUID, number: int, done: bool, ticked: list[int]) -> bool:
        change = update(Card).where(Card.book_id == book_id, Card.number == number).values(done=done, ticked=ticked)
        return bool(self.session.scalars(change.returning(Card.id)).one_or_none())

    def quote(self, owner_id: UUID, day: int) -> Card | None:
        """The next checked quote every day, from all books."""
        found = select(Card).where(
            Card.owner_id == owner_id,
            Card.card["quote"]["text"].astext.is_not(None),
            Card.chapter.not_ilike("Appendix%"),  # lists in an appendix often say the opposite of the book
        )
        count = self.session.scalar(select(func.count()).select_from(found.subquery())) or 0
        if not count:
            return None
        return self.session.scalars(
            found.order_by(Card.book_id, Card.number).offset(day * 7 % count).limit(1)
        ).one_or_none()
