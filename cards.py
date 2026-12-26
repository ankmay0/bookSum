r"""Turn a saved book into reader cards, with one small LangGraph per chapter and one for the book.

    Book:     START -> make_chapter (4 at a time) -> write_overview -> END
    Chapter:  START -> condense -> write_card -> verify -> END

    Three depths per chapter: L1 the reader card, L2 the condensed text, L3 the original passages, numbered §1, §2, ...
"""
from __future__ import annotations

import re
from itertools import groupby
from typing import Callable, TypedDict

from langfuse import get_client
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

import library
from books import BookError
from llm import ask
from tracing import traced
from verify import find_quote, fix_quotes, sentences, unsupported

SHORT = 1_500      # characters; a shorter chapter has no card of its own
LONG = 120_000     # a longer chapter gets one card per section
PIECE = 6_000      # condensed one piece at a time, so the length stays close to a quarter and each piece knows its source
NOT_A_CHAPTER = re.compile(r"(half )?title page|copyright|dedication|(table of )?contents|epigraph|acknowledge?ments|notes$|praise|index$|"
                           r"about the (author|publisher)|also by|bibliography|references$|transcriber|.*project gutenberg", re.I)

CONDENSE_PROMPT = """TEXT ({total} words):
{text}

END OF TEXT

Write the condensed version of this text for a busy reader, in about {words} words: {count} sentences and no more. Three quarters of the text goes.
Retell the main points in the same order, in your own short sentences, in paragraphs of three to five sentences with an empty line between them. Never copy whole paragraphs. \
Keep the best example, and at most one telling line quoted word for word in “ ”.
Use only the text above, add nothing. Write as the book does, never "the author says" or "the text". Write in the language of the text.
Put a short heading on the first line, then the condensed text.{again}"""

CARD_PROMPT = """CHAPTER: {title}
{text}

END OF CHAPTER

Write a reader card for this chapter, for a busy reader who has not read the book. Use only the chapter above. Plain, concrete words in the chapter's language.

one_line: the chapter in one sentence of at most 25 words.
ideas: the three to five key ideas, each one or two full sentences.
diagram: the one framework, list or sequence that explains the chapter best. kind "steps" when the order matters, otherwise "grid". \
Two to seven items, each with a label of one to five words and a detail of at most 12 words.
quotes: three memorable sentences copied word for word from the chapter, best first, 6 to 35 words each.
actions: two small things the reader can do this week, based on the chapter.
question: one quick question that checks whether the reader got the main point. answer: its short answer."""

OVERVIEW_PROMPT = """These are the opening pages and the key ideas of every chapter of one book.

author: the author's name exactly as printed in the OPENING PAGES, or an empty string if it is not there.
paragraph: the whole book in one paragraph of 60 to 90 words, from the CHAPTERS only.
ideas: the five biggest ideas of the book, from the CHAPTERS only, one short sentence each.
Write in the language of the book.

OPENING PAGES:
{opening}

CHAPTERS:
{chapters}"""


def text(limit: int) -> dict:
    return {"type": "string", "maxLength": limit}


def items(schema: dict, least: int, most: int) -> dict:
    return {"type": "array", "items": schema, "minItems": least, "maxItems": most}


def fields(**properties) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


CARD = fields(one_line=text(300), ideas=items(text(500), 3, 5),
              diagram=fields(title=text(80), kind={"enum": ["grid", "steps"]}, items=items(fields(label=text(60), detail=text(140)), 2, 7)),
              quotes=items(text(400), 1, 3), actions=items(text(300), 2, 2), question=text(300), answer=text(500))
OVERVIEW = fields(author=text(100), paragraph=text(1200), ideas=items(text(300), 5, 5))


class ChapterState(TypedDict, total=False):
    book: str
    number: int
    title: str
    rows: list       # its original passages: {rowid, page, text}
    condensed: list  # {heading, text, first, last}; first and last are § numbers
    card: dict
    report: Callable[[], None]


class CardState(TypedDict, total=False):
    book: str
    chapters: list   # ChapterState of every chapter still to do
    report: Callable[[], None]


def words(content: str) -> int:
    return len(content.split())


# ---- Which chapters get a card ----

def split_chapters(book: dict, rows: list[dict]) -> list[dict]:
    """One entry per chapter: {title, rows}. Contents pages, notes and the like are left out."""
    def size(group):
        return sum(len(row["text"]) for row in group)

    named, chapters = any(row["chapter"] for row in rows), []
    previous = None  # the chapter just before, unless it was left out
    for title, group in groupby(rows, key=lambda row: row["chapter"]):
        group = list(group)
        if named and (not title or NOT_A_CHAPTER.match(title)):
            previous = None
        elif size(group) < SHORT and named:
            if previous:
                previous["rows"] += group  # too short for a card: it stays with the chapter before it
        elif title and size(group) <= LONG:
            previous = {"title": title, "rows": group}
            chapters.append(previous)
        else:
            chapters += _cut(book, title, group)
            previous = chapters[-1]
    return chapters or [{"title": book["title"], "rows": rows}]


def _cut(book: dict, title: str, group: list[dict]) -> list[dict]:
    """A very long chapter, or a book without chapters: one entry per section, or per stretch of pages."""
    parts, size = [], 0
    for row in group:
        new_section = row["section"] and row["section"] != parts[-1]["section"] if parts else True
        if not parts or (new_section and size > SHORT) or size > 30_000:
            parts.append({"section": row["section"], "rows": []})
            size = 0
        parts[-1]["rows"].append(row)
        size += len(row["text"])
    if len(parts) > 1 and size < SHORT:
        parts[-2]["rows"] += parts.pop()["rows"]

    def name(part):
        first, last = part["rows"][0]["page"], part["rows"][-1]["page"]
        return f"{title + ', ' if title else ''}{book['unit']} {first}" + (f" to {last}" if last != first else "")
    return [{"title": part["section"] or name(part), "rows": part["rows"]} for part in parts]


# ---- One chapter ----

def condense(state: ChapterState) -> dict:
    """L2: about a quarter of the chapter, in its own order, piece by piece."""
    rows, sections = state["rows"], []
    count = max(1, round(sum(len(row["text"]) for row in rows) / PIECE))
    size = -(-len(rows) // count)  # passages per piece, rounded up
    for start in range(0, len(rows), size):
        piece = rows[start:start + size]
        heading, content = condense_piece("\n\n".join(row["text"] for row in piece))
        sections.append({"heading": heading or state["title"], "text": content, "first": start + 1, "last": start + len(piece)})
    return {"condensed": sections}


def condense_piece(source: str) -> tuple[str, str]:
    """The heading and text of one piece. A version that is much too long or short is written again once."""
    total, tries, again = words(source), [], ""
    target = max(20, total * 21 // 100)  # the model writes a little more than it is asked to
    for _ in range(2):
        reply = ask(CONDENSE_PROMPT.format(total=total, text=source, words=target, count=max(2, round(target / 17)), again=again), "condense-text")
        first, _, rest = reply.partition("\n")
        heading, content = (first.strip(), rest.strip()) if rest and words(first) <= 15 else ("", reply)
        share = words(content) / total
        tries.append((abs(share - .25), heading, content))
        if .19 <= share <= .31 or total < 200:
            break
        again = f"\nYour last version had {words(content)} words, which is too {'long' if share > .25 else 'short'}. Write {target} words this time."
    return min(tries)[1:]


def write_card(state: ChapterState) -> dict:
    """L1: the reader card."""
    return {"card": ask(CARD_PROMPT.format(title=state["title"], text="\n\n".join(row["text"] for row in state["rows"])), "write-card", CARD)}


def verify(state: ChapterState) -> dict:
    """Keep only quotes that are in the book and statements that its text backs up."""
    passages, card = [row["text"] for row in state["rows"]], state["card"]
    found = [(quote, find_quote(quote, passages)) for quote in card.pop("quotes") if words(quote) >= 5]
    number, exact = next((place for _, place in found if place), (None, None))
    quote = exact and {"text": exact, "number": number + 1, "page": state["rows"][number]["page"]}

    items = card["diagram"]["items"]
    claims = [card["one_line"], f"{card['question']} {card['answer']}", *card["ideas"], *(f"{i['label']}: {i['detail']}" for i in items)]
    wrong = unsupported("\n\n".join(passages), claims)
    ideas = [fix_quotes(idea, passages) for i, idea in enumerate(card["ideas"], 2) if i not in wrong]
    items = [item for i, item in enumerate(items, 2 + len(card["ideas"])) if i not in wrong]
    card = {"one_line": (ideas or [""])[0] if 0 in wrong else fix_quotes(card["one_line"], passages), "ideas": ideas, "quote": quote,
            "diagram": {**card["diagram"], "items": items} if len(items) > 1 else None, "actions": card["actions"],
            "question": None if 1 in wrong else card["question"], "answer": None if 1 in wrong else card["answer"]}

    condensed = []
    for section in state["condensed"]:
        parts = sentences(section["text"])
        source = "\n\n".join(passages[section["first"] - 1:section["last"]])
        wrong = unsupported(source, [part.strip() for part in parts])
        kept = "".join(part for i, part in enumerate(parts) if i not in wrong).strip()
        if kept:
            condensed.append({**section, "text": fix_quotes(kept, passages)})
    return {"card": card, "condensed": condensed}


_chapter = StateGraph(ChapterState)
_chapter.add_sequence([traced(condense), traced(write_card), traced(verify)])
_chapter.add_edge(START, "condense")
_chapter.add_edge("verify", END)
CHAPTER_GRAPH = _chapter.compile()


# ---- The whole book ----

def make_chapter(state: ChapterState) -> dict:
    if not library.get_book(state["book"]):
        raise BookError("This book was removed.")
    done = CHAPTER_GRAPH.invoke(state)
    card, rows = done["card"], state["rows"]
    diagram = card["diagram"] or {"items": []}
    shown = [card["one_line"], *card["ideas"], *card["actions"], card["quote"] and card["quote"]["text"], card["question"], card["answer"],
             *(f"{item['label']} {item['detail']}" for item in diagram["items"])]
    library.save_card(state["book"], state["number"], state["title"], rows, card, done["condensed"],
                      words(" ".join(filter(None, shown))), sum(words(s["text"]) for s in done["condensed"]))
    state["report"]()
    return {}


def write_overview(state: CardState) -> dict:
    """The book in one paragraph and its five big ideas, from the checked cards."""
    cards = [library.get_card(state["book"], card["number"]) for card in library.list_cards(state["book"])]
    chapters = "\n\n".join(f"{c['chapter']}\n{c['card']['one_line']}\n" + "\n".join(c["card"]["ideas"]) for c in cards)
    opening = [row["text"] for row in library.passages_of(state["book"])[:8]]
    found = ask(OVERVIEW_PROMPT.format(opening="\n".join(opening), chapters=chapters), "write-overview", OVERVIEW)
    parts = sentences(found["paragraph"])
    wrong = unsupported(chapters, [part.strip() for part in parts] + found["ideas"])
    author = find_quote(found["author"], opening)
    library.save_overview(state["book"], author[1] if author else "",
                          "".join(part for i, part in enumerate(parts) if i not in wrong).strip(),
                          [idea for i, idea in enumerate(found["ideas"], len(parts)) if i not in wrong])
    return {}


def each_chapter(state: CardState) -> list | str:
    return [Send("make_chapter", {**chapter, "report": state["report"]}) for chapter in state["chapters"]] or "write_overview"


_builder = StateGraph(CardState)
_builder.add_node(make_chapter)
_builder.add_node(write_overview)
_builder.add_conditional_edges(START, each_chapter, ["make_chapter", "write_overview"])
_builder.add_edge("make_chapter", "write_overview")
_builder.add_edge("write_overview", END)
CARD_GRAPH = _builder.compile()


def make_cards(book: dict, report: Callable[[str], None] = lambda step: None) -> None:
    """Make the cards a book does not have yet, so a stopped run goes on where it left off."""
    chapters = [{**chapter, "book": book["id"], "number": number}
                for number, chapter in enumerate(split_chapters(book, library.passages_of(book["id"])), 1)]
    ready = {card["number"] for card in library.list_cards(book["id"])}

    def progress():
        report(f"{len(library.list_cards(book['id']))} of {len(chapters)} cards ready")

    progress()
    with get_client().start_as_current_observation(name="make-cards", input=book["title"], metadata={"chapters": len(chapters)}):
        CARD_GRAPH.invoke({"book": book["id"], "report": progress, "chapters": [c for c in chapters if c["number"] not in ready]},
                          {"max_concurrency": 4})
