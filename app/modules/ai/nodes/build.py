"""The steps that turn a book into its two indexes."""

from langgraph.runtime import Runtime

from app.core.exceptions import BookError
from app.modules.ai.prompts.build import CHUNK_PROMPT, COMBINE_PROMPT, SINGLE_PROMPT, VERSION
from app.modules.ai.state import BuildState, Chunk, Context
from app.modules.books.parsing import find_headings, page_spans, passages, read_book
from app.modules.books.schemas import SummaryOut
from app.providers.llm import CHARS_PER_CALL, ask

MAX_TEXT_CHARS = 4_000_000
SHORT_CHAPTER = 1_500  # characters; a chapter this short is its own summary


def process_document(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Box 2: extract text, keep page boundaries, detect chapters."""
    runtime.context.report("Reading the book")
    book = read_book(state["filename"], state["data"])
    if sum(map(len, book.pages)) > MAX_TEXT_CHARS:
        raise BookError("This book is too long. Try splitting it into volumes.")
    return {"book": book, "chapters": find_headings(book, "chapter")}


# ---- Pipeline A: summarization, for general questions ----


def chunk_document(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Collect each chapter's text, then cut it into model-sized chunks."""
    book, limit = state["book"], CHARS_PER_CALL
    chunks: list[Chunk] = []
    for part in passages(book, page_spans(book, state["chapters"])):
        last = chunks[-1] if chunks else None
        if last and last["chapter"] == part["chapter"] and len(last["text"]) + len(part["text"]) < limit:
            last["text"] += "\n\n" + part["text"]
            last["last_page"] = part["page"]
        else:
            chunks.append(
                {
                    "chapter": part["chapter"],
                    "first_page": part["page"],
                    "last_page": part["page"],
                    "text": part["text"],
                }
            )
    return {"chunks": chunks}


def summarize_chunks(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """One model call per chunk. A one-chunk book gets its final summary here."""
    chunks: list[Chunk] = state["chunks"]
    summaries: list[SummaryOut] = []
    for i, chunk in enumerate(chunks, 1):
        runtime.context.report(f"Summarising part {i} of {len(chunks)}")
        if len(chunks) == 1:
            text = ask(SINGLE_PROMPT + chunk["text"], "summarise-book", VERSION)
        elif len(chunk["text"]) < SHORT_CHAPTER:
            text = chunk["text"]
        else:
            title = chunk["chapter"] or "the opening pages"
            text = ask(CHUNK_PROMPT.format(title=title) + chunk["text"], "summarise-part", VERSION)
        place = {"chapter": chunk["chapter"], "page": chunk["first_page"], "last_page": chunk["last_page"]}
        summaries.append(SummaryOut(book_id=state["id"], level="chunk", text=text, **place))
    return {"summaries": summaries}


def _combine(notes: list[SummaryOut], whole: str, words: str) -> str:
    if len(notes) == 1:
        return notes[0].text
    joined = "\n\n".join(f"PART {i} SUMMARY ({n.chapter}):\n{n.text}" for i, n in enumerate(notes, 1))
    return ask(COMBINE_PROMPT.format(whole=whole, words=words) + joined, "combine-summaries", VERSION)


def combine_summaries(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Chunk summaries -> chapter summaries -> book summary."""
    runtime.context.report("Combining the summaries")
    by_chapter: list[list[SummaryOut]] = []
    for note in state["summaries"]:
        if by_chapter and by_chapter[-1][0].chapter == note.chapter:
            by_chapter[-1].append(note)
        else:
            by_chapter.append([note])
    if len(by_chapter) == 1:  # no chapters found: go straight to the book summary
        chapters = by_chapter[0]
    else:
        chapters = [
            notes[0].model_copy(
                update={
                    "level": "chapter",
                    "last_page": notes[-1].last_page,
                    "text": _combine(notes, "chapter", "200 to 300"),
                }
            )
            for notes in by_chapter
        ]
    summary = _combine(chapters, "book", "400 to 600")
    whole = SummaryOut(
        book_id=state["id"],
        level="book",
        chapter="Whole book",
        page=1,
        last_page=len(state["book"].pages),
        text=summary,
    )
    chunk_notes = [n for notes in by_chapter if len(notes) > 1 and chapters is not notes for n in notes]
    return {"summary": summary, "summaries": [whole, *chapters, *chunk_notes]}


def store_embeddings(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Save the summaries. The outbox event saved with them embeds them right after."""
    runtime.context.report("Saving the book to the library")
    runtime.context.library.save_summaries(state["id"], state["summaries"])
    return {}


# ---- Pipeline B: page index, for precise questions ----


def detect_structure(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Chapters came from process_document; add the sections inside them."""
    return {"sections": find_headings(state["book"], "section")}


def map_pages(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Say which chapter and section every stretch of every page belongs to."""
    return {"page_map": page_spans(state["book"], state["chapters"], state["sections"])}


def index_paragraphs(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Cut the mapped pages into passages that remember their page and text offset."""
    return {"paragraphs": passages(state["book"], state["page_map"])}


def build_page_index(state: BuildState, runtime: Runtime[Context]) -> BuildState:
    """Save the passages for the search by word, and the book's own figures. The outbox embeds the passages."""
    runtime.context.library.save_passages(state["id"], state["paragraphs"], state["book"].figures)
    return {}
