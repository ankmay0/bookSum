from uuid import uuid4

from app.modules.ai.nodes.chapter import condense
from app.modules.ai.tools.chapters import split_chapters
from app.modules.books.schemas import BookOut, PassageOut
from app.providers import llm
from tests.fakes import FakeModel

BOOK = BookOut(id=uuid4(), owner_id=uuid4(), title="Sea", shelf="", unit="Page", pages=9, ready=True)


def row(text, page=1, chapter="", section=""):
    return PassageOut(book_id=BOOK.id, position=1, page=page, offset=0, chapter=chapter, section=section, text=text)


def titles(rows):
    return [chapter["title"] for chapter in split_chapters(BOOK, rows)]


def test_only_real_chapters_get_a_card():
    long = "x" * 2000
    rows = [
        row(long),
        row(long, 2, "Contents"),
        row(long, 3, "Part One"),
        row("short", 4, "Interlude"),
        row(long, 5, "Copyright Page"),
        row("short", 6, "After"),
        row(long, 7, "Praise for the book"),
        row(long, 8, "Indexing Your Life"),
        row(long, 9, "Notes"),
    ]
    assert titles(rows) == ["Part One", "Indexing Your Life"]
    assert len(split_chapters(BOOK, rows)[0]["rows"]) == 2  # the short one stays with the chapter before it


def test_long_chapters_are_cut_by_section_and_plain_books_by_pages():
    sections = [row("x" * 50_000, i, "Part 2", f"Section {i}") for i in (1, 2, 3)]
    assert titles(sections) == ["Section 1", "Section 2", "Section 3"]
    assert titles([row("x" * 16_000, i) for i in (1, 2, 3)]) == ["Page 1 to 2", "Page 3"]
    assert titles([row("tiny")]) == ["Page 1"]


def test_most_of_the_book_is_never_left_out():
    rows = [row("x" * 9000, 1, "The Project Gutenberg eBook of Sea"), row("x" * 2000, 2, "Project Gutenberg License")]
    assert titles(rows) == ["The Project Gutenberg eBook of Sea"]


def test_condensed_text_of_the_wrong_length_is_tried_again(monkeypatch):
    replies = iter(["Too long\n" + "word " * 200, "Good\n" + "word " * 60])
    model = FakeModel(condense_text=lambda prompt: next(replies))
    monkeypatch.setattr(llm, "_call", model)
    found = condense({"title": "T", "rows": [row("word " * 120), row("word " * 120)]})["condensed"]
    assert [(part.heading, part.first, part.last) for part in found] == [("Good", 1, 2)]
    assert "too long" in model.prompts("condense-text")[1]
