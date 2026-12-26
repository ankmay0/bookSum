"""The steps that make the cards of a whole book."""

from langgraph.runtime import Runtime

from app.modules.ai.graphs.chapter import CHAPTER_GRAPH
from app.modules.ai.nodes.chapter import fields, items, text, words
from app.modules.ai.prompts.cards import OVERVIEW_PROMPT, VERSION
from app.modules.ai.state import CardState, ChapterState, Context
from app.modules.ai.tools.verify import find_quote, sentences, unsupported
from app.modules.reader.schemas import CardContent, CardDraft, OverviewOut
from app.providers.llm import ask_json

OVERVIEW = fields(author=text(100), paragraph=text(1200), ideas=items(text(300), 5, 5))


def make_chapter(state: ChapterState, runtime: Runtime[Context]) -> CardState:
    """One card at all three depths, saved as soon as it is ready."""
    library = runtime.context.library
    library.book(state["book_id"])  # stops here when the book was removed meanwhile
    done, rows = CHAPTER_GRAPH.invoke(state), state["rows"]
    draft = CardDraft(
        number=state["number"],
        chapter=state["title"],
        first_position=rows[0].position,
        last_position=rows[-1].position,
        page=rows[0].page,
        last_page=rows[-1].page,
        card=done["card"],
        condensed=done["condensed"],
        card_words=words(shown(done["card"])),
        condensed_words=sum(words(part.text) for part in done["condensed"]),
        source_words=sum(words(row.text) for row in rows),
    )
    library.save_card(state["book_id"], draft)
    runtime.context.report(f"{len(library.cards(state['book_id']))} of {state['total']} cards ready")
    return {}


def shown(card: CardContent) -> str:
    """All the words on a card, for its reading time."""
    boxes = card.diagram.items if card.diagram else []
    quote = card.quote.text if card.quote else None
    parts = [card.one_line, *card.ideas, *card.actions, quote, card.question, card.answer]
    return " ".join(filter(None, [*parts, *(f"{box.label} {box.detail}" for box in boxes)]))


def write_overview(state: CardState, runtime: Runtime[Context]) -> CardState:
    """The book in one paragraph and its five big ideas, from the checked cards."""
    library, book_id = runtime.context.library, state["book_id"]
    chapters = "\n\n".join("\n".join([c.chapter, c.card.one_line, *c.card.ideas]) for c in library.cards(book_id))
    opening = [row.text for row in library.passages(book_id)[:8]]
    prompt = OVERVIEW_PROMPT.format(opening="\n".join(opening), chapters=chapters)
    found = ask_json(prompt, "write-overview", OVERVIEW, VERSION)
    parts = sentences(found["paragraph"])
    wrong = unsupported(chapters, [part.strip() for part in parts] + found["ideas"])
    author = find_quote(found["author"], opening)
    overview = OverviewOut(
        author=author[1] if author else "",
        paragraph="".join(part for i, part in enumerate(parts) if i not in wrong).strip(),
        ideas=[idea for i, idea in enumerate(found["ideas"], len(parts)) if i not in wrong],
    )
    library.save_overview(book_id, overview)
    return {}
