"""What keeps the background work right when something is away or stops."""

from time import sleep
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.modules.books import outbox, vectors
from app.routers.metrics import WorkCollector
from app.workers.tasks import jobs


@pytest.fixture
def broken_index(monkeypatch):
    def fail(*args):
        raise OSError("Qdrant is away")

    with monkeypatch.context() as broken:
        broken.setattr(vectors.VectorIndex, "replace", fail)
        yield broken


def due(sql, book):
    sql("UPDATE outbox_events SET next_try_at = now() WHERE book_id = :book", book=book)


def test_the_search_index_catches_up_after_a_failure(reader, add_book, broken_index, sql):
    book = add_book(reader, "ledger.txt", b"The keeper kept a ledger.")
    waiting = sql("SELECT attempts, next_try_at > now() FROM outbox_events WHERE book_id = :book", book=book)
    assert waiting == [(1, True), (1, True)]  # both kinds are tried again later
    assert reader.library.search_words("ledger", [book])  # the search by word works meanwhile
    broken_index.undo()
    due(sql, book)
    reader.library.update_index()
    assert reader.library.search_meaning("ledger", "original", 5, [book])


def test_an_event_that_keeps_failing_waits_for_an_administrator(
    reader, new_reader, add_book, broken_index, sql, monkeypatch
):
    monkeypatch.setattr(outbox, "MAX_ATTEMPTS", 1)
    book = add_book(reader, "ledger.txt", b"The keeper kept a ledger.")
    admin = new_reader("admin").api
    failed = [event for event in admin.get("/outbox-events").json()["items"] if event["book_id"] == book]
    assert (len(failed), failed[0]["error"]) == (2, "OSError: Qdrant is away")
    address = f"/outbox-events/{failed[0]['id']}/retry"
    assert reader.api.post(address).status_code == 403
    assert admin.post(address).json()["status"] == "waiting"
    assert admin.post(address).status_code == 409
    assert admin.post(f"/outbox-events/{uuid4()}/retry").status_code == 404
    sql("DELETE FROM outbox_events WHERE book_id = :book", book=book)


def test_one_job_is_never_done_twice(reader, queue, model):
    job = reader.upload("ledger.txt", b"The keeper kept a ledger.").json()["job_id"]
    for _ in range(3):
        jobs.run_job.apply(args=[job])
    assert model.tasks().count("summarise-book") == 1


def test_a_job_that_lost_its_worker_goes_back_to_the_queue(reader, queue, sql, monkeypatch):
    lost, fresh = (reader.upload(f"{i}.txt", f"Text {i}".encode()).json()["job_id"] for i in range(2))
    sql("UPDATE jobs SET status = 'running', updated_at = now() - interval '4 minutes' WHERE id = :id", id=lost)
    found = []
    monkeypatch.setattr(jobs, "enqueue_job", found.append)
    jobs.requeue_silent_jobs()
    assert lost in map(str, found)
    assert fresh not in map(str, found)


def test_a_long_job_shows_that_it_is_alive(reader, queue, sql):
    job = reader.upload("slow.txt", b"A slow text").json()["job_id"]
    sql("UPDATE jobs SET status = 'running', updated_at = now() - interval '4 minutes' WHERE id = :id", id=job)
    with jobs.sign_of_life(UUID(job), every=0.05):
        sleep(0.5)
    assert sql("SELECT updated_at > now() - interval '1 minute' FROM jobs WHERE id = :id", id=job) == [(True,)]


def test_numbers_for_prometheus():
    names = {metric.name for metric in WorkCollector().collect()}
    assert {"booksum_jobs", "booksum_outbox_events", "booksum_queue_length", "booksum_llm_tokens_today"} <= names


def test_the_migrations_match_the_models():
    config = Config("alembic.ini")
    command.check(config)  # fails when a model has a change without a migration
    assert len(ScriptDirectory.from_config(config).get_heads()) == 1
