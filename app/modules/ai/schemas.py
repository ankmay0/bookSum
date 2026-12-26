from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator


class AskQuestion(BaseModel):
    """Without a book or a shelf, every book is searched."""

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    book_id: UUID | None = None
    shelf: Annotated[str, Field(max_length=60)] | None = None
    chapter: Annotated[int, Field(ge=1)] | None = None  # the number of a card of that book

    @model_validator(mode="after")
    def chapter_needs_a_book(self) -> Self:
        if self.chapter and not self.book_id:
            raise ValueError("A chapter needs its book.")
        return self


class Source(BaseModel):
    kind: Literal["summary", "original"]
    book_id: UUID
    title: str
    unit: str
    chapter: str
    page: int
    last_page: int
    number: int | None
    text: str


class Answer(BaseModel):
    answer: str
    route: Literal["semantic_search", "precision_search", "read_chapter"]
    doubts: list[str] | None  # sentences the text does not back up; null when the check did not run
    sources: list[Source]
