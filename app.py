#!/usr/bin/env python3
"""bookSum: get a book's key ideas from short reader cards, go deeper where you like, and ask your books questions."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import traceback
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

import library
from books import BookError
from build import build_book
from cards import make_cards
from llm import LLMError
from question import answer_question

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(ROOT, "static")
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_QUESTION_CHARS = 2000
DEFAULT_SHELF = "My books"
CARD_JOBS: dict[str, dict] = {}  # books whose cards are being made ({"step"}), or could not be ({"error"})
ONE_BOOK_AT_A_TIME = threading.Lock()
JOBS: dict[str, dict] = {}  # books being read now, or that failed; finished books are in the library


def build_in_background(key: str, job: dict, name: str, data: bytes) -> None:
    try:
        build_book(key, name, data, job["title"], job["shelf"], lambda step: job.update(step=step))
        JOBS.pop(key)
        start_cards(key)
    except (BookError, LLMError) as exc:
        traceback.print_exc()
        job.update(status="failed", error=str(exc))
    except Exception:
        traceback.print_exc()
        job.update(status="failed", error="Something went wrong while reading this book. Please try again.")


def start_cards(key: str) -> None:
    """Make the cards in the background. The book can already be asked meanwhile."""
    if "step" not in CARD_JOBS.get(key, {}):
        CARD_JOBS[key] = {"step": "Waiting for its turn"}
        threading.Thread(target=cards_in_background, args=(key,), daemon=True).start()


def cards_in_background(key: str) -> None:
    with ONE_BOOK_AT_A_TIME:
        try:
            if book := library.get_book(key):
                make_cards(book, lambda step: CARD_JOBS.update({key: {"step": step}}))
            CARD_JOBS.pop(key)
        except Exception as exc:
            traceback.print_exc()
            plain = isinstance(exc, (BookError, LLMError))
            CARD_JOBS[key] = {"error": str(exc) if plain else "Something went wrong while making the cards. Please try again."}


def shelf_name(text) -> str:
    return " ".join(str(text or "").split())[:60] or DEFAULT_SHELF


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")  # always check for a newer page
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % args))

    def do_GET(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/"):
            return super().do_GET()
        if path == "/api/library":
            building = [job for job in list(JOBS.values()) if job["status"] == "building"]
            books = [{**book, "making": CARD_JOBS.get(book["id"])} for book in library.list_books()]
            return self._json(200, {"books": books, "building": building, "quote": library.quote_of_the_day(date.today().toordinal())})
        if path.startswith("/api/figures/"):
            return self._figure(path.removeprefix("/api/figures/"))
        key, _, card = path.removeprefix("/api/books/").partition("/cards/")
        if card:
            found = library.get_card(key, card)
            return self._json(200, found) if found else self._json(404, {"error": "This card is not ready."})
        if job := JOBS.get(key):
            return self._json(200, job)
        if book := library.get_book(key):
            return self._json(200, {**book, "status": "ready", "overview": library.get_overview(key), "cards": library.list_cards(key),
                                    "making": CARD_JOBS.get(key)})
        return self._json(404, {"error": "This book is not in the library."})

    def do_POST(self):
        parts = urlparse(self.path).path.strip("/").split("/")
        if parts == ["api", "books"]:
            return self._upload()
        if parts == ["api", "ask"]:
            return self._ask()
        if len(parts) == 4 and parts[:2] == ["api", "books"] and parts[3] == "shelf":
            return self._move(parts[2])
        if len(parts) in (4, 5) and parts[:2] == ["api", "books"] and parts[3] == "cards":
            return self._progress(parts[2], parts[4]) if len(parts) == 5 else self._make_cards(parts[2])
        return self._json(404, {"error": "This page is out of date. Refresh it to get the new version."}, close=True)

    def do_DELETE(self):
        key = urlparse(self.path).path.removeprefix("/api/books/")
        if library.get_book(key) is None:
            return self._json(404, {"error": "This book is not in the library."})
        library.delete_book(key)
        return self._json(200, {})

    def _body(self, limit: int, too_big: str) -> bytes | None:
        """Read the request body, or reply with the error and return None."""
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._json(411, {"error": "The upload size is missing."}, close=True)
        if length <= 0:
            return self._json(400, {"error": "Nothing was sent."}, close=True)
        if length > limit:
            return self._json(413, {"error": too_big}, close=True)
        return self.rfile.read(length)

    def _upload(self):
        data = self._body(MAX_UPLOAD_BYTES, "That file is over 25 MB. Try a smaller edition.")
        if data is None:
            return
        raw_name = unquote(self.headers.get("X-Filename", "")).strip()
        name = os.path.basename(raw_name.replace("\\", "/"))[:200] or "book.txt"
        key = hashlib.sha256(data).hexdigest()[:32]  # the same file is never stored twice
        title = re.sub(r"\s*\(\d+\)$", "", os.path.splitext(name)[0].replace("_", " ")).strip() or name
        job = {"id": key, "status": "building", "step": "Reading the book", "title": title,
               "shelf": shelf_name(unquote(self.headers.get("X-Shelf", "")))}
        if JOBS.get(key, {}).get("status") == "failed":
            JOBS.pop(key, None)  # try it again
        if JOBS.setdefault(key, job) is job:
            if library.get_book(key):
                JOBS.pop(key)
            else:
                threading.Thread(target=build_in_background, args=(key, job, name, data), daemon=True).start()
        return self._json(202, {"id": key})

    def _json_body(self) -> dict | None:
        body = self._body(MAX_QUESTION_CHARS * 6, "That text is too long.")
        if body is None:
            return None
        try:
            fields = json.loads(body)
        except ValueError:
            fields = None
        return fields if isinstance(fields, dict) else {}

    def _move(self, key: str):
        fields = self._json_body()
        if fields is None:
            return
        if library.get_book(key) is None:
            return self._json(404, {"error": "This book is not in the library."})
        library.move_book(key, shelf_name(fields.get("shelf")))
        return self._json(200, {})

    def _make_cards(self, key: str):
        """Try again after a failure. Cards that are ready stay."""
        if self._json_body() is None:
            return
        if library.get_book(key) is None:
            return self._json(404, {"error": "This book is not in the library."})
        start_cards(key)
        return self._json(202, {})

    def _progress(self, key: str, number: str):
        """Body: done (true or false) and ticked (positions of the actions the reader has done)."""
        fields = self._json_body()
        if fields is None:
            return
        if library.get_card(key, number) is None:
            return self._json(404, {"error": "This card is not ready."})
        ticked = fields.get("ticked")
        library.save_progress(key, number, fields.get("done") is True, [i for i in ticked if i in (0, 1)] if isinstance(ticked, list) else [])
        return self._json(200, {})

    def _figure(self, number: str):
        figure = library.get_figure(number)
        if figure is None:
            return self._json(404, {"error": "This figure is not in the library."})
        self.send_response(200)
        self.send_header("Content-Type", figure["mime"])
        self.send_header("Content-Length", str(len(figure["data"])))
        self.end_headers()
        self.wfile.write(figure["data"])

    def _ask(self):
        """Body: question, plus `book` (an id), `book` and `chapter` (a card number), or `shelf` (a name). Without any, every book is searched."""
        fields = self._json_body()
        if fields is None:
            return
        question = str(fields.get("question") or "").strip()
        if not 0 < len(question) <= MAX_QUESTION_CHARS:
            return self._json(400, {"error": "Type a question of up to 2,000 characters."})
        books = [b for b in library.list_books()
                 if fields.get("book") in (None, b["id"]) and fields.get("shelf") in (None, b["shelf"])]
        if not books:
            return self._json(404, {"error": "There is no book here to ask. Add one first."})
        chapter = None
        if fields.get("chapter") is not None:
            chapter = fields.get("book") and library.get_card(books[0]["id"], str(fields["chapter"]))
            if not chapter:
                return self._json(404, {"error": "This card is not ready."})
        try:
            result = answer_question(question, books, chapter)
        except LLMError as exc:
            traceback.print_exc()
            return self._json(502, {"error": str(exc)})
        except Exception:
            traceback.print_exc()
            return self._json(500, {"error": "Something went wrong while answering. Please try again."})
        about = {b["id"]: b for b in books}
        return self._json(200, {"answer": result["answer"], "route": result["route"], "doubts": result["doubts"], "sources": [
            {**{key: hit.get(key) for key in ("kind", "page", "last_page", "chapter", "text", "number")},
             "title": about[hit["book"]]["title"], "unit": about[hit["book"]]["unit"]} for hit in result["hits"]]})

    def _json(self, status: int, payload: dict, close: bool = False):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64  # many questions at once

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
            return  # the browser closed an idle keep-alive connection; nothing to report
        super().handle_error(request, client_address)


def make_server(host: str, port: int) -> Server:
    return Server((host, port), Handler)


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "7860"))
    httpd = make_server(host, port)
    for book in library.list_books():
        if not book["cards_ready"]:
            start_cards(book["id"])  # goes on where it stopped
    print(f"bookSum is running at http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
