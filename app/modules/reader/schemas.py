from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.shared.schemas import Schema


class Quote(BaseModel):
    text: str
    number: int  # the § it stands in
    page: int


class DiagramItem(BaseModel):
    label: str
    detail: str


class Diagram(BaseModel):
    title: str
    kind: Literal["grid", "steps"]
    items: list[DiagramItem]


class CardContent(BaseModel):
    one_line: str
    ideas: list[str]
    quote: Quote | None
    diagram: Diagram | None
    actions: list[str]
    question: str | None
    answer: str | None


class CondensedPart(BaseModel):
    heading: str
    text: str
    first: int  # made from § first to § last
    last: int


class CardDraft(BaseModel):
    """A checked card, ready to be saved."""

    number: int
    chapter: str
    first_position: int
    last_position: int
    page: int
    last_page: int
    card: CardContent
    condensed: list[CondensedPart]
    card_words: int
    condensed_words: int
    source_words: int


class CardLine(Schema):
    number: int
    chapter: str
    page: int
    last_page: int
    minutes: int
    done: bool


class CardFigure(BaseModel):
    id: UUID
    caption: str
    page: int
    number: int  # the § it belongs to


class SourcePart(BaseModel):
    page: int
    text: str


class CardDetail(CardDraft):
    """One chapter at all three depths: the card, the condensed text and the original passages."""

    book_id: UUID
    minutes: int
    done: bool
    ticked: list[int]
    figures: list[CardFigure]
    source: list[SourcePart]


class Progress(BaseModel):
    done: bool
    ticked: list[Annotated[int, Field(ge=0, le=1)]] = Field(default=[], max_length=2)


class OverviewOut(Schema):
    author: str
    paragraph: str
    ideas: list[str]


class Making(BaseModel):
    """The background work on a book: what it does now, or why it stopped."""

    step: str | None = None
    error: str | None = None


class LibraryBook(BaseModel):
    id: UUID
    title: str
    shelf: str
    unit: str
    pages: int
    status: Literal["building", "ready", "failed"]
    making: Making | None
    author: str
    cards_ready: bool
    cards: int
    cards_done: int
    minutes: int


class ChapterSummary(Schema):
    chapter: str
    page: int
    last_page: int
    text: str


class BookDetail(BaseModel):
    """Everything the book's own page shows."""

    id: UUID
    title: str
    shelf: str
    unit: str
    pages: int
    status: Literal["building", "ready", "failed"]
    making: Making | None
    summary: str
    chapters: list[ChapterSummary]
    overview: OverviewOut | None
    cards: list[CardLine]


class QuoteOfTheDay(BaseModel):
    text: str
    place: int
    book_id: UUID
    number: int
    chapter: str
    title: str
