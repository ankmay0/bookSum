"""The reader cards: nothing invented is kept, and a stopped run goes on."""

from datetime import date
from uuid import UUID

import pytest

from app.core.exceptions import AppError, BookError
from app.databases.postgres import session_scope
from app.modules.ai.services import AIService
from app.modules.books.dependencies import get_book_service, get_content_service
from app.modules.reader.services import ReaderService
from app.providers.llm import LLMError
from tests.files import make_epub, make_png

RAIN = (
    "The harbour keeper wrote: “All boats return in the end.” She waited every night for the last lamp to come home. "
)
SUN = "The orchard ripened slowly. Martha picked the red apples first and left the green ones for October. "
PICTURE = make_png(200)
FILES = {
    "OEBPS/1.xhtml": "<h1>Chapter 1 Rain</h1>" + f"<p>{RAIN * 4}</p>" * 5,
    "OEBPS/2.xhtml": "<h1>Chapter 2 Sun</h1><p>Start.</p><img src='a.png' alt='The orchard'/>"
    + f"<p>{SUN * 4}</p>" * 5,
    "OEBPS/a.png": PICTURE,
}


@pytest.fixture
def boats(reader, add_book):
    return add_book(reader, "Boats.epub", make_epub(FILES, ["1.xhtml", "2.xhtml"]), "Sea")


def card(reader, book, number):
    return reader.api.get(f"/books/{book}/cards/{number}").json()


def test_nothing_invented_is_saved(reader, boats):
    found = card(reader, boats, 1)["card"]
    assert found["ideas"] == ["She waits for the boats.", "She owns a golden ship."]
    assert (found["quote"]["text"], found["quote"]["page"]) == ("All boats return in the end.", 1)
    overview = reader.api.get(f"/books/{boats}").json()["overview"]
    assert (overview["author"], overview["paragraph"], len(overview["ideas"])) == ("", "It waits. It ends.", 4)


def test_a_quote_from_another_chapter_is_not_used(reader, boats):
    assert card(reader, boats, 2)["card"]["quote"] is None


def test_condensed_text_figures_and_source(reader, new_reader, boats):
    first, second = card(reader, boats, 1), card(reader, boats, 2)
    assert second["condensed_words"] / second["source_words"] == pytest.approx(0.25, abs=0.05)
    assert first["figures"] == []
    assert (second["figures"][0]["caption"], second["figures"][0]["number"]) == ("The orchard", 1)
    assert "orchard" in second["source"][0]["text"]
    address = f"/figures/{second['figures'][0]['id']}"
    picture = reader.api.get(address)
    assert (picture.status_code, picture.headers["content-type"], picture.content) == (200, "image/png", PICTURE)
    assert new_reader().api.get(address).status_code == 404


def test_progress_is_saved(reader, boats):
    address = f"/books/{boats}/cards/2"
    assert reader.api.patch(address, json={"done": True, "ticked": [1, 1]}).status_code == 204
    assert reader.api.patch(address, json={"done": True, "ticked": [7]}).status_code == 422
    found = card(reader, boats, 2)
    assert (found["done"], found["ticked"]) == (True, [1])
    book = reader.api.get("/library").json()["items"][0]
    assert (book["cards"], book["cards_done"], book["cards_ready"]) == (2, 1, True)
    assert reader.api.patch(f"/books/{boats}/cards/9", json={"done": True}).status_code == 404


def test_quote_of_the_day(reader, boats, sql):
    def quote():
        with session_scope() as session:
            service = ReaderService(session, get_book_service(session), get_content_service(session))
            return service.quote_of_the_day(reader.id, date(2026, 1, 3))

    found = quote()
    assert (found.text, found.title, found.chapter) == ("All boats return in the end.", "Boats", "Chapter 1 Rain")
    assert reader.api.get("/quote-of-the-day").json()["text"] == found.text
    sql("UPDATE cards SET chapter = 'Appendix A' WHERE book_id = :book AND number = 1", book=boats)
    assert quote() is None
    assert reader.api.get("/quote-of-the-day").json() is None


def test_a_stopped_run_makes_only_the_missing_cards(reader, boats, model, sql):
    sql("DELETE FROM cards WHERE book_id = :book AND number = 1", book=boats)
    model.calls.clear()
    AIService(reader.library).make_cards(UUID(boats), lambda step: None)
    assert [task for task in model.tasks() if task != "check-claims"] == [
        "condense-text",
        "write-card",
        "write-overview",
    ]


def test_a_book_removed_meanwhile_gets_no_cards(reader, boats, model):
    book, library = UUID(boats), reader.library
    drafts = library.cards(book)
    reader.api.delete(f"/books/{boats}")
    with pytest.raises(BookError, match="removed"):
        library.save_card(book, drafts[0])
    with pytest.raises(AppError):
        AIService(library).make_cards(book, lambda step: None)


def test_ask_one_chapter(reader, boats, model):
    model.replies["write-answer"] = "She waits [§1]. INVENTED [§1]."
    reply = reader.ask("Who waits?", book_id=boats, chapter=1)
    answer = reply.json()
    assert (reply.status_code, answer["route"], answer["doubts"]) == (200, "read_chapter", ["INVENTED"])
    assert [(source["number"], source["chapter"]) for source in answer["sources"]] == [(1, "Chapter 1 Rain")]
    assert "orchard" not in model.prompts("write-answer")[0]
    assert reader.ask("Hi", book_id=boats, chapter=9).status_code == 404
    assert reader.ask("Hi", chapter=1).status_code == 422


def test_a_failure_is_shown_and_can_be_tried_again(reader, queue, model):
    model.replies["write-card"] = LLMError("No model.")
    book = reader.upload("Boats.epub", make_epub(FILES, ["1.xhtml", "2.xhtml"])).json()["book_id"]
    queue.run()
    found = reader.api.get(f"/books/{book}").json()
    assert (found["status"], found["making"]["error"]) == ("ready", "No model.")
    del model.replies["write-card"]
    assert reader.api.post(f"/books/{book}/jobs").status_code == 202
    queue.run()
    found = reader.api.get(f"/books/{book}").json()
    assert (len(found["cards"]), found["making"]) == (2, None)
    assert found["overview"]
