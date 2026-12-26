import http.client
import json
import threading
import unittest
from unittest.mock import patch

import app
import cards
import library
import question
import verify

RAIN = "The harbour keeper wrote: “All boats return in the end.” She waited every night for the last lamp to come home. "
SUN = "The orchard ripened slowly. Martha picked the red apples first and left the green ones for October. "


def row(text, page=1, chapter="", section="", rowid=0):
    return {"rowid": rowid, "page": page, "offset": 0, "chapter": chapter, "section": section, "text": text}


def model(prompt, task, schema=None):
    """Stands in for Qwen: it copies a quarter of the text, and slips in one made-up quote and one made-up idea."""
    if task == "condense-text":
        text = prompt.split("words):\n")[1].split("\n\nEND OF TEXT")[0].split()
        return "Waiting\n\n" + " ".join(text[:len(text) // 4])
    if task == "write-card":
        return {"one_line": "A keeper waits.", "ideas": ["She waits for the boats.", "She owns “a golden ship”.", "INVENTED"],
                "diagram": {"title": "The wait", "kind": "steps", "items": [{"label": "Dusk", "detail": "lamps"}, {"label": "Night", "detail": "waiting"}]},
                "quotes": ["Never trust the sea at night", "all boats return in the end"], "actions": ["Wait.", "Look."],
                "question": "Who waits?", "answer": "The keeper."}
    if task == "write-overview":
        return {"author": "Nobody Known", "paragraph": "It waits. INVENTED. It ends.", "ideas": ["One", "Two", "Three", "Four", "INVENTED"]}
    claims = prompt.split("STATEMENTS:\n")[1].split("\n\n")[0].splitlines()
    return {str(i): "no" if "INVENTED" in claim else "yes" for i, claim in enumerate(claims, 1)}


def models():
    return patch.multiple("cards", ask=model), patch.multiple("verify", ask=model)


class VerifyTests(unittest.TestCase):
    def test_quotes_must_be_in_the_book(self):
        passages = ["First.", "He said:\n“Do not wait; the time will\nnever be just right.” Then he left."]
        self.assertEqual(verify.find_quote("do not wait, the time will never be “just right”", passages),
                         (1, "Do not wait; the time will never be just right."))
        for wrong in ("the time will always be right", "", "...", "o not wait"):
            self.assertIsNone(verify.find_quote(wrong, passages))

    def test_made_up_quotes_lose_their_marks(self):
        self.assertEqual(verify.fix_quotes('She said "do not Wait," and "go home".', ["Do not wait."]), "She said “Do not wait,” and go home.")

    def test_sentences_join_to_the_same_text(self):
        text = "One. Two!  “Three?” Four\n\nFive 3.5 six."
        self.assertEqual("".join(verify.sentences(text)), text)
        self.assertEqual(len(verify.sentences(text)), 5)


class ChapterTests(unittest.TestCase):
    BOOK = {"id": "b", "title": "Sea", "unit": "Page"}

    def titles(self, rows):
        return [chapter["title"] for chapter in cards.split_chapters(self.BOOK, rows)]

    def test_only_real_chapters_get_a_card(self):
        long = "x" * 2000
        rows = [row(long), row(long, 2, "Contents"), row(long, 3, "Part One"), row("short", 4, "Interlude"), row(long, 5, "Copyright Page"),
                row("short", 6, "After"), row(long, 7, "Praise for the book"), row(long, 8, "Indexing Your Life"), row(long, 9, "Notes")]
        self.assertEqual(self.titles(rows), ["Part One", "Indexing Your Life"])
        self.assertEqual(len(cards.split_chapters(self.BOOK, rows)[0]["rows"]), 2)  # the short one stays with the chapter before it

    def test_long_chapters_are_cut_by_section_and_plain_books_by_pages(self):
        sections = [row("x" * 50_000, i, "Part 2", f"Section {i}") for i in (1, 2, 3)]
        self.assertEqual(self.titles(sections), ["Section 1", "Section 2", "Section 3"])
        self.assertEqual(self.titles([row("x" * 16_000, i) for i in (1, 2, 3)]), ["Page 1 to 2", "Page 3"])
        self.assertEqual(self.titles([row("tiny")]), ["Page 1"])

    def test_condensed_text_of_the_wrong_length_is_tried_again(self):
        with patch.object(cards, "ask", side_effect=["Too long\n" + "word " * 200, "Good\n" + "word " * 60]) as asked:
            found = cards.condense({"title": "T", "rows": [row("word " * 120), row("word " * 120)]})["condensed"]
        self.assertEqual([(s["heading"], s["first"], s["last"]) for s in found], [("Good", 1, 2)])
        self.assertIn("too long", asked.call_args.args[0])


class CardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library.add_summaries("boats", [{"level": "book", "chapter": "Whole book", "first_page": 1, "last_page": 2, "text": "A sea story."}])
        library.save_book("boats", "Boats", "Sea", "Page", 2, 1.0)
        library.add_passages("boats", [{k: v for k, v in row(text * 20, page, name).items() if k != "rowid"}
                                       for page, name, text in ((1, "Rain", RAIN), (2, "Sun", SUN))])
        library.add_figures("boats", [{"page": 2, "offset": 5, "caption": "The orchard", "mime": "image/png", "data": b"picture"}])
        cls.addClassCleanup(library.delete_book, "boats")
        with models()[0], models()[1]:
            cards.make_cards(library.get_book("boats"))
        cls.httpd = app.make_server("127.0.0.1", 0)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.httpd.server_close)
        cls.addClassCleanup(cls.httpd.shutdown)

    def request(self, method, path, body=None):
        conn = http.client.HTTPConnection(*self.httpd.server_address, timeout=10)
        conn.request(method, path, body=body and json.dumps(body))
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response.status, data if response.headers["Content-Type"].startswith("image") else json.loads(data)

    def test_nothing_invented_is_saved(self):
        card = library.get_card("boats", 1)["card"]
        self.assertEqual(card["ideas"], ["She waits for the boats.", "She owns a golden ship."])
        self.assertEqual(card["quote"], {"text": "All boats return in the end.", "number": 1, "page": 1})
        overview = library.get_overview("boats")
        self.assertEqual((overview["author"], overview["paragraph"], len(overview["ideas"])), ("", "It waits. It ends.", 4))

    def test_a_quote_from_another_chapter_is_not_used(self):
        self.assertIsNone(library.get_card("boats", 2)["card"]["quote"])

    def test_condensed_text_figures_and_source(self):
        first, second = (self.request("GET", f"/api/books/boats/cards/{n}")[1] for n in (1, 2))
        self.assertAlmostEqual(second["condensed_words"] / second["source_words"], .25, delta=.05)
        self.assertEqual((first["figures"], second["figures"][0]["caption"], second["figures"][0]["number"]), ([], "The orchard", 1))
        self.assertIn("orchard", second["source"][0]["text"])
        self.assertEqual(self.request("GET", f"/api/figures/{second['figures'][0]['id']}"), (200, b"picture"))
        self.assertEqual(self.request("GET", "/api/figures/999")[0], 404)

    def test_progress_is_saved(self):
        self.assertEqual(self.request("POST", "/api/books/boats/cards/2", {"done": True, "ticked": [1, 7, "x"]})[0], 200)
        card = library.get_card("boats", 2)
        self.assertEqual((card["done"], card["ticked"]), (1, [1]))
        book = next(b for b in self.request("GET", "/api/library")[1]["books"] if b["id"] == "boats")
        self.assertEqual((book["cards"], book["cards_done"], book["cards_ready"]), (2, 1, 1))
        self.assertEqual(self.request("POST", "/api/books/boats/cards/9", {"done": True})[0], 404)

    def test_quote_of_the_day(self):
        quote = library.quote_of_the_day(3)
        self.assertEqual((quote["text"], quote["place"], quote["title"], quote["chapter"]), ("All boats return in the end.", 1, "Boats", "Rain"))
        library.run("UPDATE cards SET chapter = 'Appendix A' WHERE book = 'boats' AND number = 1")
        self.addCleanup(library.run, "UPDATE cards SET chapter = 'Rain' WHERE book = 'boats' AND number = 1")
        self.assertIsNone(library.quote_of_the_day(3))

    def test_a_stopped_run_makes_only_the_missing_cards(self):
        library.run("DELETE FROM cards WHERE book = 'boats' AND number = 1")
        asked = []
        with patch.object(cards, "ask", side_effect=lambda *a: asked.append(a[1]) or model(*a)), models()[1]:
            cards.make_cards(library.get_book("boats"))
        self.assertEqual(asked, ["condense-text", "write-card", "write-overview"])

    def test_a_removed_book_gets_no_cards(self):
        with models()[0], models()[1], self.assertRaises(cards.BookError):
            cards.make_chapter({"book": "gone", "number": 1})
        library.save_card("gone", 1, "x", [row("x")], {}, [], 1, 1)
        self.assertIsNone(library.get_card("gone", 1))

    def test_ask_one_chapter(self):
        with patch.object(question, "ask", return_value="She waits [§1]. INVENTED [§1].") as asked, models()[1]:
            status, reply = self.request("POST", "/api/ask", {"question": "Who waits?", "book": "boats", "chapter": 1})
        self.assertEqual((status, reply["route"], reply["doubts"]), (200, "read_chapter", ["INVENTED"]))
        self.assertEqual([(s["number"], s["chapter"]) for s in reply["sources"]], [(1, "Rain")])
        self.assertNotIn("orchard", asked.call_args.args[0])
        for body in ({"book": "boats", "chapter": 9}, {"chapter": 1}):
            self.assertEqual(self.request("POST", "/api/ask", {"question": "Hi", **body})[0], 404)
        self.assertEqual(question.cited("[§3], [§5-7] and [§ 9 – § 10]"), {3, 5, 6, 7, 9, 10})

    def test_a_failure_is_shown_and_can_be_tried_again(self):
        library.run("DELETE FROM cards WHERE book = 'boats' AND number = 2")
        with patch.object(cards, "ask", side_effect=cards.BookError("No model.")), patch("sys.stderr"):
            app.CARD_JOBS["boats"] = {}
            app.cards_in_background("boats")
        self.assertEqual(self.request("GET", "/api/books/boats")[1]["making"], {"error": "No model."})
        with models()[0], models()[1]:
            self.assertEqual(self.request("POST", "/api/books/boats/cards", {"again": True})[0], 202)
            while app.CARD_JOBS.get("boats"):
                threading.Event().wait(.05)
        self.assertEqual(len(library.list_cards("boats")), 2)


if __name__ == "__main__":
    unittest.main()
