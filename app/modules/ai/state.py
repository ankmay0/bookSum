"""What each graph passes from step to step, and what every step can use."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, TypedDict
from uuid import UUID

from app.modules.ai.tools.library import Library
from app.modules.books.parsing import Heading, ParsedBook, PassageText, Span
from app.modules.books.schemas import BookOut, Hit, PassageOut, SummaryOut
from app.modules.reader.schemas import CardContent, CardDetail, CondensedPart


@dataclass
class Context:
    """Not part of the state: the reader's library, and where to say how far the work is."""

    library: Library
    report: Callable[[str], None] = lambda step: None


class Chunk(TypedDict):
    chapter: str
    first_page: int
    last_page: int
    text: str


class BuildState(TypedDict, total=False):
    id: UUID
    filename: str
    data: bytes
    book: ParsedBook
    chapters: list[Heading]
    # Pipeline A
    chunks: list[Chunk]
    summaries: list[SummaryOut]
    summary: str
    # Pipeline B
    sections: list[Heading]
    page_map: list[Span]
    paragraphs: list[PassageText]


class ChapterPlan(TypedDict):
    """A chapter that gets a card, with its original passages."""

    title: str
    rows: list[PassageOut]


class ChapterState(TypedDict, total=False):
    book_id: UUID
    number: int
    total: int  # cards the book will have
    title: str
    rows: list[PassageOut]
    draft: dict[str, Any]  # the card as the model wrote it, not checked yet
    condensed: list[CondensedPart]
    card: CardContent


class CardState(TypedDict, total=False):
    book_id: UUID
    chapters: list[ChapterState]  # every chapter still to do


class QuestionState(TypedDict, total=False):
    question: str
    books: list[BookOut]
    chapter: CardDetail | None  # when the question is about one chapter
    route: Literal["semantic_search", "precision_search", "read_chapter"]
    parts: list[SummaryOut]  # lines of the contents list the question is about
    page: int | None
    search: str  # corrected key words
    hits: list[Hit]
    material: str  # the text the answer was written from
    answer: str
    doubts: list[str] | None  # sentences the check could not find in the text; None when the check did not run
