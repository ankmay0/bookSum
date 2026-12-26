"""Adding, asking, moving and removing books through the API."""

from uuid import uuid4

import pytest
from redis import Redis

from app.core.config import get_settings
from app.providers.llm import LLMError
from app.providers.storage import get_storage

LEDGER = b"The lighthouse keeper kept a ledger."


def test_upload_ask_move_and_delete(reader, add_book, model, sql):
    model.replies["write-answer"] = "She kept a ledger [Part 1]."
    book = add_book(reader, "my book (1).txt", LEDGER, "Sea stories")
    found = reader.api.get(f"/books/{book}").json()
    assert (found["title"], found["shelf"], found["summary"]) == ("my book", "Sea stories", "A sea story.")

    again = reader.upload("again.txt", LEDGER)  # the same file is not read twice
    assert (again.status_code, again.json()["book_id"]) == (202, book)
    assert model.tasks().count("summarise-book") == 1

    for scope in ({"book_id": book}, {"shelf": "Sea stories"}, {}):
        reply = reader.ask("Where is the ledger mentioned?", **scope)
        answer = reply.json()
        assert (reply.status_code, answer["route"], answer["doubts"]) == (200, "precision_search", [])
        assert (answer["sources"][0]["title"], answer["sources"][0]["text"]) == ("my book", LEDGER.decode())
    assert reader.ask(" ").status_code == 422
    assert reader.ask("Hi", shelf="Empty").status_code == 404

    assert reader.api.patch(f"/books/{book}", json={"shelf": " Old   tales "}).json()["shelf"] == "Old tales"
    assert reader.api.patch(f"/books/{book}", json={"shelf": "  "}).status_code == 422
    assert [b["shelf"] for b in reader.api.get("/library").json()["items"]] == ["Old tales"]

    assert reader.api.delete(f"/books/{book}").status_code == 204
    assert reader.api.get(f"/books/{book}").status_code == 404
    for table in ("summaries", "passages", "cards", "overviews", "jobs"):
        assert sql(f"SELECT 1 FROM {table} WHERE book_id = :book", book=book) == []


def test_removing_a_book_clears_its_files_and_vectors(reader, add_book):
    book = add_book(reader, "ledger.txt", LEDGER)

    def files():
        return get_storage().client.list_objects_v2(Bucket="booksum", Prefix=f"books/{book}/").get("KeyCount")

    assert files() == 1
    assert reader.library.search_meaning("ledger", "original", 5, [book])
    reader.api.delete(f"/books/{book}")
    reader.library.update_index()
    assert files() == 0
    assert reader.library.search_meaning("ledger", "original", 5, [book]) == []


def test_unreadable_books_say_why(reader, queue):
    assert "Unsupported file type" in reader.upload("book.docx", b"hello").json()["message"]
    assert reader.upload("book.txt", b"").status_code == 422
    book = reader.upload("book.txt", b"   ").json()
    queue.run()
    job = reader.api.get(book["status_url"].removeprefix("/api/v1")).json()
    assert job["status"] == "failed"
    assert "No readable text" in job["error"]


def test_a_silent_model_is_tried_again_and_then_reported_plainly(reader, queue, model):
    model.replies["summarise-book"] = LLMError("Qwen is not available.")
    book = reader.upload("book.txt", b"Some book text").json()["book_id"]
    queue.run()
    assert model.tasks().count("summarise-book") == 4  # once, and three more times
    found = reader.api.get(f"/books/{book}").json()
    assert (found["status"], found["making"]["error"]) == ("failed", "Qwen is not available.")


def test_unknown_book(reader):
    book = uuid4()
    calls = [
        reader.api.get(f"/books/{book}"),
        reader.api.delete(f"/books/{book}"),
        reader.api.patch(f"/books/{book}", json={"shelf": "x"}),
        reader.api.get(f"/books/{book}/cards/1"),
        reader.api.patch(f"/books/{book}/cards/1", json={"done": True}),
        reader.api.post(f"/books/{book}/jobs"),
        reader.api.get(f"/jobs/{book}"),
        reader.api.get(f"/figures/{book}"),
        reader.ask("Hi", book_id=str(book)),
        reader.api.get("/other"),
    ]
    assert [reply.status_code for reply in calls] == [404] * len(calls)
    assert all(set(reply.json()) == {"code", "message", "request_id"} for reply in calls)


def test_the_library_comes_in_pages(reader, queue):
    for i in range(3):
        reader.upload(f"{i}.txt", f"Book {i}".encode())
    page = reader.api.get("/library", params={"limit": 2, "offset": 2}).json()
    assert (len(page["items"]), page["total"], page["limit"], page["offset"]) == (1, 3, 2, 2)
    assert reader.api.get("/library", params={"limit": 1000}).status_code == 422


@pytest.mark.parametrize("status", ["queued", "running"])
def test_a_second_request_returns_the_job_that_runs(reader, queue, sql, status):
    first = reader.upload("book.txt", b"Some text").json()
    sql("UPDATE jobs SET status = :status WHERE id = :id", status=status, id=first["job_id"])
    assert reader.api.post(f"/books/{first['book_id']}/jobs").json() == first
    assert len(queue) == 1


def test_a_new_job_really_reaches_the_queue(reader):
    broker = Redis.from_url(get_settings().broker_url)
    broker.delete("celery")
    reader.upload("book.txt", b"Some text")
    assert broker.llen("celery") == 1
    broker.delete("celery")
