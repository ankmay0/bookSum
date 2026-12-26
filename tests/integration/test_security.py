"""Who can do what: missing token, wrong role, somebody else's book, and other websites."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.modules.auth import services
from app.providers import llm
from tests.fakes import token

PUBLIC = {
    "/health/live",
    "/health/ready",
    *(f"/api/v1/auth/{name}" for name in ("login", "callback", "refresh", "logout")),
}
ENDPOINTS = [
    (method.upper(), path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
    if path not in PUBLIC
]


@pytest.fixture
def browser(reader):
    """A browser with a sign-in cookie, as the page uses it."""
    return TestClient(app, cookies={"booksum_access": token(reader.id)})


@pytest.mark.parametrize(("method", "path"), ENDPOINTS)
def test_every_private_endpoint_needs_a_sign_in(method, path):
    address = path.replace("{number}", "1")
    for name in ("book_id", "job_id", "figure_id", "event_id"):
        address = address.replace(f"{{{name}}}", "0e2f7a3c-4b1d-4c62-9f58-6f3f0a7b1c2d")
    reply = TestClient(app).request(method, address)
    assert (reply.status_code, reply.json()["code"]) == (401, "not_signed_in")


def test_the_list_of_endpoints_is_not_empty():
    assert len(ENDPOINTS) >= 14


def test_a_token_without_a_role_is_not_enough(reader):
    reply = TestClient(app).get("/api/v1/library", headers={"Authorization": f"Bearer {token(reader.id, 'guest')}"})
    assert reply.status_code == 403


def test_administration_is_for_administrators(reader, new_reader):
    assert reader.api.get("/outbox-events").status_code == 403
    assert new_reader("admin").api.get("/outbox-events").status_code == 200


def test_somebody_elses_book_does_not_exist(reader, new_reader, add_book):
    book = add_book(reader, "secret.txt", b"The secret is in the garden.")
    job = reader.api.post(f"/books/{book}/jobs").json()["job_id"]
    other = new_reader("user", "admin").api
    calls = [
        other.get(f"/books/{book}"),
        other.delete(f"/books/{book}"),
        other.patch(f"/books/{book}", json={"shelf": "Mine"}),
        other.post(f"/books/{book}/jobs"),
        other.get(f"/books/{book}/cards/1"),
        other.patch(f"/books/{book}/cards/1", json={"done": True}),
        other.get(f"/jobs/{job}"),
        other.post("/ai/questions", json={"question": "What is the secret?", "book_id": book}),
        other.post("/ai/questions", json={"question": "What is the secret?"}),
    ]
    assert [reply.status_code for reply in calls] == [404] * len(calls)
    assert other.get("/library").json()["total"] == 0
    assert reader.api.get(f"/books/{book}").status_code == 200


def test_another_website_cannot_use_the_cookies(browser, reader, queue):
    book = reader.upload("a.txt", b"Text").json()["book_id"]
    assert browser.get("/api/v1/auth/me").json()["id"] == str(reader.id)
    reply = browser.delete(f"/api/v1/books/{book}", headers={"Origin": "https://evil.example"})
    assert reply.status_code == 403
    assert browser.delete(f"/api/v1/books/{book}", headers={"Origin": "http://testserver"}).status_code == 204


def test_sign_in_refresh_and_sign_out(reader, monkeypatch):
    sent = []

    def keycloak(url, data, timeout):
        sent.append((url.rsplit("/", 1)[1], data))
        tokens = {
            "access_token": token(reader.id),
            "expires_in": 300,
            "refresh_token": "again",
            "refresh_expires_in": 1000,
        }
        return httpx.Response(200, json=tokens)

    monkeypatch.setattr(services.httpx, "post", keycloak)
    page = TestClient(app, follow_redirects=False)
    start = page.get("/api/v1/auth/login")
    query = httpx.URL(start.headers["location"]).params
    assert (start.status_code, query["code_challenge_method"]) == (302, "S256")
    callback = "/api/v1/auth/callback"
    assert page.get(callback, params={"code": "abc", "state": "wrong"}).status_code == 401
    done = page.get(callback, params={"code": "abc", "state": query["state"]})
    assert (done.status_code, done.headers["location"]) == (302, "/")
    assert all("HttpOnly" in line and "SameSite=lax" in line for line in done.headers.get_list("set-cookie")[:2])
    assert sent[0][1]["code_verifier"]
    assert page.get(callback, params={"code": "abc", "state": query["state"]}).status_code == 401  # only once

    assert page.get("/api/v1/auth/me").json()["name"] == "reader"
    assert page.post("/api/v1/auth/refresh").status_code == 204
    assert page.post("/api/v1/auth/logout").status_code == 204
    assert [name for name, _ in sent] == ["token", "token", "logout"]
    assert page.get("/api/v1/auth/me").status_code == 401
    assert page.post("/api/v1/auth/refresh").status_code == 401


def test_too_many_requests(reader, monkeypatch):
    monkeypatch.setattr(get_settings(), "questions_per_minute", 2)
    assert [reader.ask("Hi").status_code for _ in range(3)] == [404, 404, 429]


def test_daily_tokens_run_out(monkeypatch):
    llm.current_user.set("somebody")
    monkeypatch.setattr(get_settings(), "tokens_per_day", 100)
    llm._count("tokens:somebody", 99)
    llm._check_budget(100)
    llm._count("tokens:somebody", 1)
    with pytest.raises(llm.TooManyRequestsError, match="today's limit"):
        llm.ask("Hello", "test")


def test_big_uploads_stop_early(reader):
    reply = reader.api.post("/books", content=b"x", headers={"Content-Length": str(30 * 1024 * 1024)})
    assert (reply.status_code, reply.json()["code"]) == (422, "too_large")


def test_safe_headers_and_request_ids(browser):
    page = browser.get("/", headers={"X-Request-ID": "my-request-1"})
    assert "bookSum" in page.text
    assert page.headers["cache-control"] == "no-cache"  # browsers always check for a newer page
    assert page.headers["x-request-id"] == "my-request-1"
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    reply = browser.get("/api/v1/library", headers={"X-Request-ID": "bad id\t"})
    assert reply.headers["cache-control"] == "no-store"
    assert len(reply.headers["x-request-id"]) == 32


def test_an_unexpected_error_shows_no_details(browser, monkeypatch):
    monkeypatch.setattr("app.modules.reader.services.ReaderService.library", lambda *args: 1 / 0)
    reply = browser.get("/api/v1/library")
    assert (reply.status_code, reply.json()["code"]) == (500, "internal_error")
    assert "division" not in reply.text


def test_health():
    page = TestClient(app)
    assert page.get("/health/live").json() == {"status": "ok"}
    assert page.get("/health/ready").json() == {"postgres": "ok", "redis": "ok", "qdrant": "ok"}
