"""The graphs have the shape of the diagram, and the small decisions inside them are right."""

from itertools import pairwise
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.ai.graphs.build import BUILD_GRAPH, PIPELINE_A, PIPELINE_B
from app.modules.ai.graphs.chapter import CHAPTER_GRAPH
from app.modules.ai.graphs.question import QUESTION_GRAPH
from app.modules.ai.nodes import question
from app.modules.books.schemas import BookOut, Hit, SummaryOut
from app.providers import llm
from tests.fakes import FakeModel

SEA, WEATHER = (
    BookOut(id=uuid4(), owner_id=uuid4(), title=title, shelf="", unit="Part", pages=1, ready=True)
    for title in ("Sea", "Weather")
)


def edges(graph):
    return {(edge.source, edge.target) for edge in graph.get_graph().edges}


def line(chapter, book=WEATHER):
    level = "book" if chapter == "Whole book" else "chapter"
    return SummaryOut(book_id=book.id, level=level, chapter=chapter, page=1, last_page=1, text="note")


def runtime(lines):
    return SimpleNamespace(context=SimpleNamespace(library=SimpleNamespace(contents=lambda books: lines)))


def test_graphs_match_the_diagram():
    found = edges(BUILD_GRAPH)
    for pipeline in (PIPELINE_A, PIPELINE_B):
        assert set(pairwise(["process_document", *(step.__name__ for step in pipeline), "__end__"])) <= found
    found = edges(QUESTION_GRAPH)
    for search in ("semantic_search", "precision_search"):
        assert {("route_question", search), (search, "write_answer")} <= found
    assert {("read_chapter", "write_answer"), ("write_answer", "check_answer")} <= found
    assert edges(CHAPTER_GRAPH) == set(pairwise(["__start__", "condense", "write_card", "verify", "__end__"]))


def test_router_uses_the_contents_list(monkeypatch):
    reply = {"route": "general", "parts": ["Weather | Chapter 2 Sun"] * 2, "page": None, "search": "sun"}
    model = FakeModel(choose_search=reply)
    monkeypatch.setattr(llm, "_call", model)
    lines = [line("Whole book"), line("Chapter 1 Rain"), line("Chapter 2 Sun")]
    found = question.route_question({"question": "summarise chaptr 2", "books": [WEATHER]}, runtime(lines))
    choices = model.calls[0][2]["properties"]["parts"]["items"]["enum"]
    assert choices == ["Weather | Whole book", "Weather | Chapter 1 Rain", "Weather | Chapter 2 Sun"]
    assert (found["route"], found["parts"]) == ("semantic_search", [lines[2]])


def test_a_part_includes_its_chapters():
    names = ("Whole book", "Part One", "Habit 1", "Habit 2", "Part Two", "Habit 3", "Appendix A")
    lines = [line(name) for name in names]
    assert question.with_inner_chapters([lines[1], lines[2]], lines) == lines[1:4]
    assert question.with_inner_chapters([lines[4]], lines) == lines[4:6]
    assert question.with_inner_chapters([lines[0]], lines) == lines[:1]


@pytest.mark.parametrize(("books", "label"), [([SEA], "[Part 1]"), ([SEA, WEATHER], "[Sea, Part 1]")])
def test_labels_name_the_book_when_there_are_several(monkeypatch, books, label):
    model = FakeModel()
    monkeypatch.setattr(llm, "_call", model)
    hit = Hit(kind="original", book_id=SEA.id, chapter="", page=1, last_page=1, text="A whale.")
    question.write_answer({"question": "whale", "books": books, "hits": [hit]}, runtime([]))
    assert label in model.prompts("write-answer")[0]


def test_nothing_found_is_said_without_the_model(monkeypatch):
    model = FakeModel()
    monkeypatch.setattr(llm, "_call", model)
    found = question.write_answer({"question": "whale", "books": [SEA], "hits": []}, runtime([]))
    assert "could not find" in found["answer"]
    assert model.calls == []


def test_an_answer_survives_a_failed_check(monkeypatch):
    monkeypatch.setattr(llm, "_call", FakeModel(check_claims=llm.LLMError("away")))
    hit = Hit(kind="original", book_id=SEA.id, chapter="", page=1, last_page=1, text="A whale.")
    assert question.check_answer({"answer": "A whale.", "hits": [hit], "material": "A whale."}) == {"doubts": None}


def test_cited_numbers():
    assert question.cited("[§3], [§5-7] and [§ 9 – § 10]") == {3, 5, 6, 7, 9, 10}
