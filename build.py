r"""Turn one uploaded book into its two indexes, with one small LangGraph.

    START -> process_document -> Pipeline A -> END
                             \-> Pipeline B -> END

    Pipeline A: chunk_document -> summarize_chunks -> combine_summaries -> store_embeddings
    Pipeline B: detect_structure -> map_pages -> index_paragraphs -> build_page_index
"""
from __future__ import annotations

import time
from typing import Callable, TypedDict

from langfuse import get_client
from langgraph.graph import END, START, StateGraph

import library
from books import Book, BookError, find_headings, page_spans, passages, read_book, split_book
from llm import CHARS_PER_CALL, ask
from tracing import traced

MAX_TEXT_CHARS = 4_000_000
SHORT_CHAPTER = 1_500  # characters; a chapter this short is its own summary

SINGLE_PROMPT = (
    "Summarise this book in about 400 to 600 words. Cover what kind of book it is, its central themes or "
    "argument, the key people or ideas, how it develops, and what a reader takes away. If the text is short, "
    "write less instead of padding. Write in the language of the book.\n\nBOOK TEXT:\n"
)
CHUNK_PROMPT = (
    "The text below is from {title}, in a book. In about 200 to 300 words, summarise it: the main "
    "events, ideas and people, plus anything needed to follow the rest of the book. Only use the text below and write in its language. "
    "Do not call it a part or an excerpt.\n\nTEXT:\n"
)
COMBINE_PROMPT = (
    "Below are summaries of consecutive parts of one {whole}, in order. Using only them, write one overall "
    "summary of the whole {whole} in about {words} words: what it is, its central themes or argument, key "
    "people or ideas, how it develops, and the main takeaways. Write in the same language as the summaries and do not mention the parts or the summaries.\n\n"
)


class BuildState(TypedDict, total=False):
    id: str
    filename: str
    data: bytes
    report: Callable[[str], None]
    book: Book
    chapters: list      # (page, offset, title)
    # Pipeline A
    chunks: list        # {chapter, first_page, last_page, text}
    summaries: list     # {level, chapter, first_page, last_page, text}
    summary: str
    # Pipeline B
    sections: list      # (page, offset, title)
    page_map: list      # {page, start, end, chapter, section}
    paragraphs: list    # {page, offset, chapter, section, text}


def process_document(state: BuildState) -> dict:
    """Box 2: extract text, keep page boundaries, detect chapters."""
    state["report"]("Reading the book")
    book = read_book(state["filename"], state["data"])
    if sum(map(len, book.pages)) > MAX_TEXT_CHARS:
        raise BookError("This book is too long. Try splitting it into volumes.")
    return {"book": book, "chapters": find_headings(book, "chapter")}


# ---- Pipeline A: summarization, for general questions ----

def chunk_document(state: BuildState) -> dict:
    """Collect each chapter's text, then cut it into model-sized chunks."""
    book, limit = state["book"], CHARS_PER_CALL
    chunks = []
    for part in passages(book, page_spans(book, state["chapters"])):
        last = chunks[-1] if chunks else None
        if last and last["chapter"] == part["chapter"] and len(last["text"]) + len(part["text"]) < limit:
            last["text"] += "\n\n" + part["text"]
            last["last_page"] = part["page"]
        else:
            chunks.append({"chapter": part["chapter"], "first_page": part["page"],
                           "last_page": part["page"], "text": part["text"]})
    return {"chunks": chunks}


def summarize_chunks(state: BuildState) -> dict:
    """One model call per chunk. A one-chunk book gets its final summary here."""
    chunks, summaries = state["chunks"], []
    for i, chunk in enumerate(chunks, 1):
        state["report"](f"Summarising part {i} of {len(chunks)}")
        if len(chunks) == 1:
            text = ask(SINGLE_PROMPT + chunk["text"], "summarise-book")
        elif len(chunk["text"]) < SHORT_CHAPTER:
            text = chunk["text"]
        else:
            title = chunk["chapter"] or "the opening pages"
            text = ask(CHUNK_PROMPT.format(title=title) + chunk["text"], "summarise-part")
        summaries.append({**chunk, "level": "chunk", "text": text})
    return {"summaries": summaries}


def _combine(notes: list[dict], whole: str, words: str) -> str:
    if len(notes) == 1:
        return notes[0]["text"]
    joined = "\n\n".join(f"PART {i} SUMMARY ({n['chapter']}):\n{n['text']}" for i, n in enumerate(notes, 1))
    return ask(COMBINE_PROMPT.format(whole=whole, words=words) + joined, "combine-summaries")


def combine_summaries(state: BuildState) -> dict:
    """Chunk summaries -> chapter summaries -> book summary."""
    state["report"]("Combining the summaries")
    by_chapter: list[list[dict]] = []
    for note in state["summaries"]:
        if by_chapter and by_chapter[-1][0]["chapter"] == note["chapter"]:
            by_chapter[-1].append(note)
        else:
            by_chapter.append([note])
    if len(by_chapter) == 1:  # no chapters found: go straight to the book summary
        chapters = by_chapter[0]
    else:
        chapters = [{**notes[0], "level": "chapter", "last_page": notes[-1]["last_page"],
                     "text": _combine(notes, "chapter", "200 to 300")} for notes in by_chapter]
    summary = _combine(chapters, "book", "400 to 600")
    whole = {"level": "book", "chapter": "Whole book", "first_page": 1, "last_page": len(state["book"].pages), "text": summary}
    chunk_notes = [n for notes in by_chapter if len(notes) > 1 and chapters is not notes for n in notes]
    return {"summary": summary, "summaries": [whole, *chapters, *chunk_notes]}


def store_embeddings(state: BuildState) -> dict:
    """Save the summaries, and embed them and every original passage."""
    state["report"]("Saving the book to the library")
    book = state["book"]
    library.add_summaries(state["id"], state["summaries"])
    rows = [{**s, "kind": "summary", "page": s["first_page"]} for s in state["summaries"]]
    rows += [{**p, "kind": "original", "last_page": p["page"]} for p in passages(book, page_spans(book, state["chapters"]))]
    library.add_vectors(state["id"], rows)
    return {}


# ---- Pipeline B: page index, for precise questions ----

def detect_structure(state: BuildState) -> dict:
    """Chapters came from process_document; add the sections inside them."""
    return {"sections": find_headings(state["book"], "section")}


def map_pages(state: BuildState) -> dict:
    """Say which chapter and section every stretch of every page belongs to."""
    return {"page_map": page_spans(state["book"], state["chapters"], state["sections"])}


def index_paragraphs(state: BuildState) -> dict:
    """Cut the mapped pages into passages that remember their page and text offset."""
    return {"paragraphs": passages(state["book"], state["page_map"])}


def build_page_index(state: BuildState) -> dict:
    """Save the passages in the SQLite full-text table, and the book's own figures."""
    library.add_passages(state["id"], state["paragraphs"])
    library.add_figures(state["id"], state["book"].figures)
    return {}


process_document = traced(process_document)
PIPELINE_A = [traced(step) for step in (chunk_document, summarize_chunks, combine_summaries, store_embeddings)]
PIPELINE_B = [traced(step) for step in (detect_structure, map_pages, index_paragraphs, build_page_index)]

_builder = StateGraph(BuildState)
_builder.add_node(process_document)
_builder.add_edge(START, "process_document")
for pipeline in (PIPELINE_A, PIPELINE_B):
    _builder.add_sequence(pipeline)
    _builder.add_edge("process_document", pipeline[0].__name__)
    _builder.add_edge(pipeline[-1].__name__, END)
BUILD_GRAPH = _builder.compile()


def build_book(book_id: str, filename: str, data: bytes, title: str, shelf: str,
               report: Callable[[str], None] = lambda step: None) -> None:
    """Read, summarise and save one book. A book that fails leaves nothing behind."""
    started = time.monotonic()
    library.delete_book(book_id)  # leftovers of a build that was cut off
    with get_client().start_as_current_observation(name="build-book", input=title, metadata={"shelf": shelf}) as trace:
        try:
            state = BUILD_GRAPH.invoke({"id": book_id, "filename": filename, "data": data, "report": report})
            book = state["book"]
            library.save_book(book_id, title, shelf, book.unit, len(book.pages), round(time.monotonic() - started, 1))
        except Exception:
            library.delete_book(book_id)
            raise
        trace.update(output=state["summary"], metadata={"pages": len(book.pages), "chapters": len(state["chapters"])})
