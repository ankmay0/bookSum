"""The three things the model does: read a book, make its cards, answer a question."""

from collections.abc import Callable
from typing import NamedTuple
from uuid import UUID

from langfuse import get_client, propagate_attributes

from app.core.exceptions import NotFoundError
from app.modules.ai.graphs.build import BUILD_GRAPH
from app.modules.ai.graphs.cards import CARD_GRAPH
from app.modules.ai.graphs.question import QUESTION_GRAPH
from app.modules.ai.schemas import Answer, AskQuestion, Source
from app.modules.ai.state import ChapterState, Context
from app.modules.ai.tools.chapters import split_chapters
from app.modules.ai.tools.library import Library
from app.providers.llm import current_user

CARDS_AT_ONCE = 4
MAX_STEPS = 25  # no graph has a loop, so this only stops a mistake


class BookFacts(NamedTuple):
    unit: str
    pages: int


class AIService:
    def __init__(self, library: Library) -> None:
        self.library, self.user = library, str(library.owner_id)
        current_user.set(self.user)  # whose daily tokens the model calls use

    def build_book(self, book_id: UUID, report: Callable[[str], None]) -> BookFacts:
        """Read, summarise and index one book."""
        filename, data = self.library.original(book_id)
        self.library.clear(book_id)
        with (
            propagate_attributes(user_id=self.user),
            get_client().start_as_current_observation(name="build-book", input=str(book_id)) as trace,
        ):
            state = BUILD_GRAPH.invoke(
                {"id": book_id, "filename": filename, "data": data},
                {"recursion_limit": MAX_STEPS},
                context=Context(self.library, report),
            )
            book = state["book"]
            trace.update(
                output=state["summary"], metadata={"pages": len(book.pages), "chapters": len(state["chapters"])}
            )
        self.library.update_index()
        return BookFacts(book.unit, len(book.pages))

    def make_cards(self, book_id: UUID, report: Callable[[str], None]) -> None:
        """Make the cards a book does not have yet, so a stopped run goes on where it left off."""
        plans = split_chapters(self.library.book(book_id), self.library.passages(book_id))
        ready = {card.number for card in self.library.cards(book_id)}
        missing = [
            ChapterState(book_id=book_id, number=number, total=len(plans), title=plan["title"], rows=plan["rows"])
            for number, plan in enumerate(plans, 1)
            if number not in ready
        ]
        report(f"{len(ready)} of {len(plans)} cards ready")
        with (
            propagate_attributes(user_id=self.user),
            get_client().start_as_current_observation(
                name="make-cards", input=str(book_id), metadata={"chapters": len(plans)}
            ),
        ):
            CARD_GRAPH.invoke(
                {"book_id": book_id, "chapters": missing},
                {"max_concurrency": CARDS_AT_ONCE, "recursion_limit": MAX_STEPS},
                context=Context(self.library, report),
            )

    def answer(self, ask: AskQuestion) -> Answer:
        books = self.library.books(ask.book_id, ask.shelf)
        if not books:
            raise NotFoundError("There is no book here to ask. Add one first.")
        chapter = self.library.card(books[0].id, ask.chapter) if ask.chapter else None
        with (
            propagate_attributes(user_id=self.user),
            get_client().start_as_current_observation(name="answer-question", input=ask.question) as trace,
        ):
            state = QUESTION_GRAPH.invoke(
                {"question": ask.question, "books": books, "chapter": chapter},
                {"recursion_limit": MAX_STEPS},
                context=Context(self.library),
            )
            trace.update(output=state["answer"], metadata={"route": state["route"], "books": len(books)})
        about = {book.id: book for book in books}
        sources = [
            Source(**hit.model_dump(), title=about[hit.book_id].title, unit=about[hit.book_id].unit)
            for hit in state["hits"]
        ]
        return Answer(answer=state["answer"], route=state["route"], doubts=state["doubts"], sources=sources)
