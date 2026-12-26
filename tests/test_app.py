import http.client
import json
import threading
import time
import unittest
import urllib.request
from unittest.mock import patch

import app
import build
import library
import question
from llm import LLMError


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = app.make_server("127.0.0.1", 0)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.no_cards = patch.object(app, "start_cards")  # test_cards.py covers the cards
        cls.no_cards.start()

    @classmethod
    def tearDownClass(cls):
        cls.no_cards.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response.status, data

    def post_book(self, name, body, shelf=""):
        return self.request("POST", "/api/books", body,
                            {"X-Filename": name, "X-Shelf": shelf, "Content-Type": "application/octet-stream"})

    def wait_for_book(self, name, body, shelf=""):
        """Upload, then poll like the page does."""
        status, reply = self.post_book(name, body, shelf)
        self.assertEqual(status, 202)
        key = json.loads(reply)["id"]
        for _ in range(300):
            job = json.loads(self.request("GET", f"/api/books/{key}")[1])
            if job["status"] != "building":
                return key, job
            time.sleep(0.05)
        self.fail("the book never finished")

    def ask(self, **payload):
        return self.request("POST", "/api/ask", json.dumps(payload))

    def test_serves_upload_page(self):
        status, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"bookSum", body)

    def test_browsers_always_check_for_a_newer_page(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as page:
            self.assertEqual(page.headers["Cache-Control"], "no-cache")

    def test_rejects_empty_upload(self):
        self.assertEqual(self.post_book("book.txt", b"")[0], 400)

    def test_unreadable_books_fail_with_a_plain_message(self):
        with patch("sys.stderr"):
            self.assertIn("Unsupported file type", self.wait_for_book("book.docx", b"hello")[1]["error"])
            self.assertIn("No readable text", self.wait_for_book("book.txt", b"   ")[1]["error"])

    @patch.object(question, "unsupported", lambda source, claims: set())
    @patch.object(build, "ask", return_value="A good book about lighthouses.")
    @patch.object(question, "ask")
    def test_upload_ask_move_and_delete(self, answered, summarized):
        answered.side_effect = lambda prompt, task, schema=None: (
            {"route": "exact", "parts": [], "page": None, "search": "ledger"} if schema else "She kept a ledger [Part 1].")
        text = b"The lighthouse keeper kept a ledger."
        key, book = self.wait_for_book("my%20book%20(1).txt", text, "Sea%20stories")
        self.assertEqual((book["title"], book["shelf"], book["summary"]), ("my book", "Sea stories", "A good book about lighthouses."))
        self.assertEqual(self.wait_for_book("again.txt", text)[1]["title"], "my book")  # the same file is not read twice
        self.assertEqual(summarized.call_count, 1)

        for scope in ({"book": key}, {"shelf": "Sea stories"}, {}):
            status, body = self.ask(question="Where is the ledger mentioned?", **scope)
            reply = json.loads(body)
            self.assertEqual((status, reply["route"]), (200, "precision_search"))
            self.assertEqual(reply["doubts"], [])
            self.assertEqual((reply["sources"][0]["title"], reply["sources"][0]["text"]), ("my book", text.decode()))
        self.assertEqual(self.ask(question=" ")[0], 400)
        self.assertEqual(self.request("POST", "/api/ask", '["x"]')[0], 400)
        self.assertEqual(self.ask(question="Hi", shelf="Empty")[0], 404)

        self.assertEqual(self.request("POST", f"/api/books/{key}/shelf", '{"shelf": " Old   tales "}')[0], 200)
        self.assertEqual(json.loads(self.request("GET", "/api/library")[1])["books"][0]["shelf"], "Old tales")
        self.assertEqual(self.request("DELETE", f"/api/books/{key}")[0], 200)
        self.assertEqual(self.request("GET", f"/api/books/{key}")[0], 404)
        self.assertEqual(library.search_words("ledger", 5, [key]), [])

    @patch.object(build, "ask", side_effect=LLMError("Qwen is not available."))
    def test_model_failure_is_reported_plainly(self, summarized):
        with patch("sys.stderr"):
            _, job = self.wait_for_book("book.txt", b"Some book text")
        self.assertEqual((job["status"], job["error"]), ("failed", "Qwen is not available."))

    def test_unknown_book(self):
        for method, path in (("GET", ""), ("DELETE", ""), ("POST", "/shelf"), ("GET", "/cards/1"), ("POST", "/cards"), ("POST", "/cards/1")):
            self.assertEqual(self.request(method, f"/api/books/nope{path}", "{}")[0], 404)
        self.assertEqual(self.ask(question="Hi", book="nope")[0], 404)

    def test_unknown_post_path(self):
        status, _ = self.request("POST", "/api/other", b"x", {"Content-Length": "1"})
        self.assertEqual(status, 404)

    def test_client_disconnects_are_not_logged_as_errors(self):
        with patch.object(app.ThreadingHTTPServer, "handle_error") as base:
            with patch("sys.exc_info", return_value=(None, ConnectionResetError(), None)):
                self.httpd.handle_error(None, ("127.0.0.1", 0))
            base.assert_not_called()
            with patch("sys.exc_info", return_value=(None, RuntimeError("boom"), None)):
                self.httpd.handle_error(None, ("127.0.0.1", 0))
            base.assert_called_once()


if __name__ == "__main__":
    unittest.main()
