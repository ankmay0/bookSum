"""The steps that answer one question."""

import re
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from langfuse import get_client, observe
from langgraph.runtime import Runtime

from app.modules.ai.prompts.question import ANSWER_PROMPT, ROUTE_PROMPT, VERSION
from app.modules.ai.state import Context, QuestionState
from app.modules.ai.tools.library import Library
from app.modules.ai.tools.verify import sentences, unsupported
from app.modules.books.schemas import BookOut, Hit, SummaryOut
from app.providers.llm import LLMError, ask, ask_json

# shortcut: longer chapters are cut here, about 90 pages. Search inside the chapter if books need more.
CHAPTER_CHARS = 200_000


def route_schema(lines: list[str]) -> dict[str, Any]:
    """The only replies the model can give; it can only pick lines that exist."""
    return {
        "type": "object",
        "properties": {
            "route": {"enum": ["general", "exact"]},
            "parts": {"type": "array", "items": {"enum": lines}, "maxItems": 12},
            "page": {"type": ["integer", "null"]},
            "search": {"type": "string", "maxLength": 200},
        },
        "required": ["route", "parts", "page", "search"],
        "additionalProperties": False,
    }


def route_question(state: QuestionState, runtime: Runtime[Context]) -> QuestionState:
    """Box 4: match the question to the books' real contents list and choose the search."""
    titles = {book.id: book.title for book in state["books"]}
    # shortcut: the whole contents list goes in the prompt, search it first when a library passes a few hundred books.
    lines = {
        f"{titles[line.book_id]} | {line.chapter}": line for line in runtime.context.library.contents(list(titles))
    }
    prompt = ROUTE_PROMPT.format(contents="\n".join(lines), question=state["question"])
    found = ask_json(prompt, "choose-search", route_schema(list(lines)), VERSION)
    return {
        "route": "precision_search" if found["route"] == "exact" else "semantic_search",
        "parts": with_inner_chapters([lines[line] for line in found["parts"]], list(lines.values())),
        "page": found["page"],
        "search": found["search"],
    }


def with_inner_chapters(picked: list[SummaryOut], lines: list[SummaryOut]) -> list[SummaryOut]:
    """ "Part Two" also means the chapters inside it, up to the next Part."""
    found: list[SummaryOut] = []
    for part in picked:
        found.append(part)
        kind = part.chapter.split()[0].lower()
        for line in lines[lines.index(part) + 1 :] if kind in ("part", "book") else ():
            if line.book_id != part.book_id or line.chapter.split()[0].lower() in (kind, "appendix"):
                break
            found.append(line)
    return [part for i, part in enumerate(found) if part not in found[:i]]


def word_hits(state: QuestionState, library: Library, books: list[UUID], parts: Sequence[SummaryOut] = ()) -> list[Hit]:
    """Exact quotes first, then the key words."""
    quoted = re.findall(r"[\"“]([^\"”]{3,})[\"”]", state["question"])
    hits = [hit for quote in quoted if re.search(r"\w", quote) for hit in library.search_quote(quote, 4, books)]
    return hits + (library.search_words(state["search"], books, parts) if re.search(r"\w", state["search"]) else [])


def record_input(state: QuestionState) -> None:
    """What the search was asked, for the Langfuse trace."""
    parts = [part.chapter for part in state["parts"]]
    get_client().update_current_span(
        input={"question": state["question"], "search": state["search"], "page": state["page"], "parts": parts}
    )


def unique(hits: list[Hit]) -> list[Hit]:
    return list({(hit.book_id, hit.page, hit.text): hit for hit in hits}.values())


@observe(name="semantic-search", as_type="retriever", capture_input=False)
def semantic_search(state: QuestionState, runtime: Runtime[Context]) -> QuestionState:
    """General questions: the summaries of the parts asked about, plus original passages that support them."""
    record_input(state)
    library, books, parts = runtime.context.library, [book.id for book in state["books"]], state["parts"]
    text = f"{state['question']} {state['search']}"
    hits = [to_hit(part) for part in parts] or library.search_meaning(text, "summary", 4, books)
    hits += library.search_meaning(text, "original", 6, books, parts)
    if parts:  # the chosen part can be wrong, so always look a little outside it
        hits += library.search_meaning(text, "original", 3, books)
    hits += word_hits(state, library, books)[:4]
    return {"hits": unique(hits)}


def to_hit(part: SummaryOut) -> Hit:
    return Hit(kind="summary", **part.model_dump(exclude={"level"}))


@observe(name="precision-search", as_type="retriever", capture_input=False)
def precision_search(state: QuestionState, runtime: Runtime[Context]) -> QuestionState:
    """Exact questions: the named page, or the words themselves, backed up by the closest passages in meaning."""
    record_input(state)
    library, books = runtime.context.library, [book.id for book in state["books"]]
    if state["page"] and (hits := library.read_page(state["page"], books)):
        return {"hits": hits}
    words = word_hits(state, library, books, state["parts"]) + word_hits(
        state, library, books
    )  # the chosen part first, then everywhere
    return {"hits": unique(words + library.search_meaning(state["question"], "original", 5, books))}


def read_chapter(state: QuestionState) -> QuestionState:
    """A question about one chapter: read the whole chapter, no search needed."""
    chapter, size = state["chapter"], 0
    hits: list[Hit] = []
    if chapter is None:
        raise ValueError("read_chapter needs a chapter")
    for number, part in enumerate(chapter.source, 1):
        size += len(part.text)
        if size <= CHAPTER_CHARS:
            place = {"page": part.page, "last_page": part.page, "number": number}
            hits.append(Hit(kind="original", book_id=chapter.book_id, chapter=chapter.chapter, text=part.text, **place))
    return {"route": "read_chapter", "hits": hits}


def cited(answer: str) -> set[int]:
    """The § numbers in an answer, such as [§3] and [§5-7]."""
    found: set[int] = set()
    for first, last in re.findall(r"§\s*(\d+)(?:\s*[-–]\s*§?\s*(\d+))?", answer):
        found.update(range(int(first), int(last or first) + 1))
    return found


def label(hit: Hit | SummaryOut, books: dict[UUID, BookOut]) -> str:
    """How the answer names a text: [§3], [Page 7] or, with more books, [Title, Page 7]."""
    if isinstance(hit, Hit) and hit.number:
        return f"§{hit.number}"
    book = books[hit.book_id]
    pages = f"{book.unit} {hit.page}" + (f"-{hit.last_page}" if hit.last_page != hit.page else "")
    return f"{book.title}, {pages}" if len(books) > 1 else pages


def write_answer(state: QuestionState, runtime: Runtime[Context]) -> QuestionState:
    """Box 5: the LLM explains the retrieved text and cites its pages."""
    hits, books = state["hits"], {book.id: book for book in state["books"]}
    if not hits:
        return {"answer": "I could not find a matching passage in these books."}
    one_chapter = state.get("chapter") is not None
    found_in = list({hit.book_id for hit in hits})
    contents = (
        [] if one_chapter else runtime.context.library.contents(found_in)
    )  # so that names and lists are never cut short
    names = "\n".join(f"[{label(line, books)}] {line.chapter}" for line in contents)
    material = "\n\n".join(f"[{label(hit, books)}] {hit.kind.upper()} {hit.chapter}\n{hit.text}" for hit in hits)
    prompt = ANSWER_PROMPT.format(
        example=label(hits[0], books), contents=names, material=material, question=state["question"]
    )
    answer = ask(prompt, "write-answer", VERSION)
    if one_chapter:
        hits = [hit for hit in hits if hit.number in cited(answer)]
    return {"answer": answer, "hits": hits, "material": f"{names}\n\n{material}"}


def check_answer(state: QuestionState) -> QuestionState:
    """Read the answer against the same text once more. The reader is told about sentences that it does not back up."""
    claims = [claim for part in sentences(state["answer"]) if (claim := re.sub(r"\[[^\]]*\]\.?", "", part).strip())]
    if not state["hits"]:
        return {"doubts": None}
    try:
        wrong = unsupported(state["material"], claims)
    except LLMError:
        return {"doubts": None}  # the answer is still useful without the check
    return {"doubts": [claim for i, claim in enumerate(claims) if i in wrong]}
