"""Which parts of a book get a reader card."""

import re
from itertools import groupby

from app.modules.ai.state import ChapterPlan
from app.modules.books.schemas import BookOut, PassageOut

SHORT = 1_500  # characters; a shorter chapter has no card of its own
LONG = 120_000  # a longer chapter gets one card per section
NOT_A_CHAPTER = re.compile(
    r"(half )?title page|copyright|dedication|(table of )?contents|epigraph|acknowledge?ments|notes$|praise|index$|"
    r"about the (author|publisher)|also by|bibliography|references$|transcriber|.*project gutenberg",
    re.I,
)


def split_chapters(book: BookOut, rows: list[PassageOut]) -> list[ChapterPlan]:
    """One entry per chapter: {title, rows}. Contents pages, notes and the like are left out."""

    def size(group: list[PassageOut]) -> int:
        return sum(len(row.text) for row in group)

    named = any(row.chapter for row in rows)
    chapters: list[ChapterPlan] = []
    previous: ChapterPlan | None = None  # the chapter just before, unless it was left out
    for title, found in groupby(rows, key=lambda row: row.chapter):
        group = list(found)
        extra = not title or NOT_A_CHAPTER.match(title)
        if named and extra and size(group) < size(rows) / 2:  # half a book is never just a licence page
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
    return chapters or [{"title": book.title, "rows": rows}]


def _cut(book: BookOut, title: str, passages: list[PassageOut]) -> list[ChapterPlan]:
    """A very long chapter, or a book without chapters: one entry per section, or per stretch of pages."""
    parts: list[dict] = []
    size = 0
    for row in passages:
        new_section = row.section and row.section != parts[-1]["section"] if parts else True
        if not parts or (new_section and size > SHORT) or size > 30_000:
            parts.append({"section": row.section, "rows": []})
            size = 0
        parts[-1]["rows"].append(row)
        size += len(row.text)
    if len(parts) > 1 and size < SHORT:
        parts[-2]["rows"] += parts.pop()["rows"]

    def name(part: dict) -> str:
        first, last = part["rows"][0].page, part["rows"][-1].page
        return f"{title + ', ' if title else ''}{book.unit} {first}" + (f" to {last}" if last != first else "")

    return [{"title": part["section"] or name(part), "rows": part["rows"]} for part in parts]
