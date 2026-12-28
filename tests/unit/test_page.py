from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.middleware import RequestMiddleware
from app.routers.page import mount_page


@pytest.fixture
def page(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("the app")
    (tmp_path / "assets" / "index-1a2b.js").write_text("code")
    app = FastAPI()
    app.add_middleware(RequestMiddleware)
    mount_page(app, tmp_path)
    return TestClient(app)


@pytest.mark.parametrize("path", ["/", "/ask?shelf=A.B", "/books/1/chapters/2/source", "/api", "/api.html"])
def test_every_screen_opens_the_app(page: TestClient, path: str) -> None:
    reply = page.get(path)
    assert (reply.status_code, reply.text) == (200, "the app")
    assert reply.headers["cache-control"] == "no-cache"  # so a new version is seen at once


def test_built_files_are_kept_by_the_browser(page: TestClient) -> None:
    assert "immutable" in page.get("/assets/index-1a2b.js").headers["cache-control"]


@pytest.mark.parametrize("path", ["/api/v1/nothing", "/assets/old.js"])
def test_other_missing_addresses_are_not_found(page: TestClient, path: str) -> None:
    assert page.get(path).status_code == 404


def test_the_api_starts_without_a_built_page(tmp_path: Path) -> None:
    app = FastAPI()
    mount_page(app, tmp_path / "missing")
    assert TestClient(app).get("/").status_code == 404
