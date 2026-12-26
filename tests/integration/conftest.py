"""Real PostgreSQL, Redis, Qdrant and file storage. Only the model and Keycloak are stand-ins."""

from uuid import uuid4

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.databases.postgres import get_engine, session_scope
from app.databases.qdrant import get_qdrant
from app.databases.redis import get_cache
from app.main import app
from app.modules.ai.tools.library import Library
from app.modules.books import dependencies
from app.providers import llm
from app.workers.tasks.jobs import run_job
from tests.fakes import JWKS, FakeModel, token


@pytest.fixture(scope="session", autouse=True)
def databases():
    """Empty test databases with the tables from the migrations."""
    with get_engine().begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    get_cache().flushall()
    get_qdrant().delete_collection(get_settings().qdrant_collection)
    get_qdrant.cache_clear()


@pytest.fixture(autouse=True)
def keycloak(monkeypatch):
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: JWKS)


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(llm, "_call", fake)
    return fake


class Queue(list):
    """The jobs sent to the queue. run() does the work of the worker, until nothing is left."""

    def run(self):
        while self:
            run_job.apply(args=[str(self.pop(0))])


@pytest.fixture
def queue(monkeypatch):
    jobs = Queue()
    monkeypatch.setattr(dependencies, "enqueue_job", jobs.append)
    return jobs


class Reader:
    """A signed-in reader with an own, empty library."""

    def __init__(self, *roles):
        self.id = uuid4()
        self.api = TestClient(app, headers={"Authorization": f"Bearer {token(self.id, *roles)}"})
        self.api.base_url = self.api.base_url.join("/api/v1")
        self.library = Library(self.id)

    def upload(self, name, data, shelf=""):
        return self.api.post("/books", files={"file": (name, data)}, data={"shelf": shelf})

    def ask(self, question, **scope):
        return self.api.post("/ai/questions", json={"question": question, **scope})


@pytest.fixture
def new_reader():
    return Reader


@pytest.fixture
def reader():
    return Reader()


@pytest.fixture
def add_book(queue, model):
    """Upload a book and do all its background work."""

    def add(reader, name, data, shelf=""):
        reply = reader.upload(name, data, shelf)
        assert reply.status_code == 202, reply.text
        queue.run()
        return reply.json()["book_id"]

    return add


@pytest.fixture
def sql():
    def run(statement, **values):
        with session_scope() as session:
            result = session.execute(text(statement), values)
            rows = result.all() if result.returns_rows else []
            session.commit()
            return rows

    return run
