"""Reading a book into the library, and finding its texts again."""

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.modules.ai.nodes import build, question
from app.modules.ai.state import Context
from app.providers import storage

RAIN = "Chapter 1 Rain\n" + "Rain fell on the harbour and the boats stayed in. " * 40
SUN = (
    "Chapter 2 Sun\n"
    + "The orchard ripened in a long dry summer. " * 40
    + "\n\nMartha said the violet key opens the cellar."
)
TEXT = f"{RAIN}\n\n{SUN}".encode()
SEARCHES = [question.precision_search, question.semantic_search]


@pytest.fixture
def books(reader, add_book):
    weather = add_book(reader, "Weather.txt", TEXT, "Nature")
    sea = add_book(reader, "Sea.txt", b"The violet whale swam under the ice.", "Stories")
    return SimpleNamespace(weather=UUID(weather), sea=UUID(sea))


@pytest.fixture
def search(reader, books):
    def run(step, text, chosen=None, parts=(), page=None):
        chosen = chosen or [books.weather]
        state = {
            "question": text,
            "search": text,
            "page": page,
            "parts": [line for line in reader.library.contents(chosen) if line.chapter in parts],
            "books": [book for book in reader.library.books() if book.id in chosen],
        }
        return step(state, SimpleNamespace(context=Context(reader.library)))["hits"]

    return run


def test_one_call_per_chapter_then_one_for_the_book(reader, add_book, model):
    add_book(reader, "Weather.txt", TEXT)
    first, _, whole = model.prompts("summarise-part") + model.prompts("combine-summaries")
    assert "from Chapter 1 Rain" in first
    assert "orchard" not in first
    assert "PART 2 SUMMARY (Chapter 2 Sun)" in whole


def test_long_chapter_is_combined_before_the_book(reader, add_book, model, monkeypatch):
    monkeypatch.setattr(build, "CHARS_PER_CALL", 1600)
    monkeypatch.setattr(build, "SHORT_CHAPTER", 0)
    book = add_book(reader, "Long.txt", TEXT)
    *_, chapter, whole = model.prompts("combine-summaries")
    assert "consecutive parts of one chapter" in chapter
    assert "consecutive parts of one book" in whole
    assert [line.level for line in reader.library.contents([UUID(book)])] == ["book", "chapter", "chapter"]


def test_a_failed_book_can_be_tried_again(reader, queue, model, monkeypatch):
    save = storage.Storage.save
    with monkeypatch.context() as broken:
        reply = reader.upload("Broken.txt", TEXT).json()
        broken.setattr(build, "passages", lambda *args: 1 / 0)
        queue.run()
    assert storage.Storage.save is save
    book = reader.api.get(f"/books/{reply['book_id']}").json()
    assert (book["status"], book["making"]["error"]) == (
        "failed",
        "Something went wrong while reading this book. Please try again.",
    )
    assert reader.ask("Hello?").status_code == 404  # an unfinished book is never searched
    assert reader.api.post(f"/books/{reply['book_id']}/jobs").status_code == 202
    queue.run()
    assert reader.api.get(f"/books/{reply['book_id']}").json()["status"] == "ready"
    passages = reader.library.passages(UUID(reply["book_id"]))
    assert [p.position for p in passages] == list(range(1, len(passages) + 1))  # nothing is there twice


def test_precision_search_finds_words_quotes_parts_and_pages(search):
    find = question.precision_search
    assert "violet key" in search(find, "violet key")[0].text
    assert "violet key" in search(find, 'Find "key opens the cellar"')[0].text
    assert search(find, "harbour", parts=("Chapter 1 Rain",))[0].chapter == "Chapter 1 Rain"
    assert all(hit.page == 1 for hit in search(find, "anything", page=1))
    assert search(find, 'NEAR( OR "* AND? & | ! <-> :*')  # search operators in a question are harmless
    assert search(find, "'; DROP TABLE books; --")


def test_words_match_by_their_stem_and_without_accents(search, reader, add_book):
    cafe = UUID(add_book(reader, "Cafe.txt", "Zoë kept walking to the café.".encode()))
    assert [hit.book_id for hit in reader.library.search_words("cafe walks", [cafe])]


def test_a_named_chapter_brings_its_own_summary(search):
    hits = search(question.semantic_search, "summarise it", parts=("Chapter 2 Sun",))
    assert (hits[0].kind, hits[0].chapter) == ("summary", "Chapter 2 Sun")
    assert any(hit.kind == "original" and "orchard" in hit.text for hit in hits)


@pytest.mark.parametrize("step", SEARCHES)
def test_a_wrongly_chosen_chapter_does_not_hide_the_answer(search, step):
    hits = search(step, "violet key", parts=("Chapter 1 Rain",))
    assert any("violet key" in hit.text for hit in hits)


@pytest.mark.parametrize("step", SEARCHES)
def test_only_the_chosen_books_are_searched(search, books, step):
    assert {hit.book_id for hit in search(step, "violet")} == {books.weather}
    both = [books.weather, books.sea]
    assert {hit.book_id for hit in search(step, "violet", both)} == set(both)


def test_another_readers_vectors_are_never_found(new_reader, books):
    stranger = new_reader()
    assert stranger.library.search_meaning("violet whale", "original", 5, [books.sea]) == []


def test_simultaneous_questions_do_not_mix(reader, books):
    def search(i):
        word, book = (("harbour", books.weather), ("whale", books.sea))[i % 2]
        hits = reader.library.search_words(word, [book])
        return hits and all(word in hit.text and hit.book_id == book for hit in hits)

    with ThreadPoolExecutor(12) as pool:
        assert all(pool.map(search, range(200)))
