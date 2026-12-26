import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import build
import cards
import library
import question

RAIN = "Chapter 1 Rain\n" + "Rain fell on the harbour and the boats stayed in. " * 40
SUN = "Chapter 2 Sun\n" + "The orchard ripened in a long dry summer. " * 40 + "\n\nMartha said the violet key opens the cellar."
TEXT = f"{RAIN}\n\n{SUN}".encode()


def edges(graph):
    return {(e.source, e.target) for e in graph.get_graph().edges}


class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(build, "ask", side_effect=lambda prompt, task: f"note on {prompt[:30]}") as cls.asked:
            build.build_book("weather", "book.txt", TEXT, "Weather", "Nature")
        with patch.object(build, "ask", return_value="A sea story."):
            build.build_book("sea", "sea.txt", b"The violet whale swam under the ice.", "Sea", "Stories")
        cls.addClassCleanup(lambda: [library.delete_book(key) for key in ("weather", "sea")])

    def state(self, text, books=("weather",), parts=(), page=None):
        lines = library.contents(list(books))
        return {"question": text, "search": text, "page": page, "parts": [p for p in lines if p["chapter"] in parts],
                "books": [b for b in library.list_books() if b["id"] in books]}

    def test_graphs_match_the_diagram(self):
        found = edges(build.BUILD_GRAPH)
        for pipeline in (build.PIPELINE_A, build.PIPELINE_B):
            names = ["process_document", *(step.__name__ for step in pipeline), "__end__"]
            for pair in zip(names, names[1:]):
                self.assertIn(pair, found)
        found = edges(question.QUESTION_GRAPH)
        for search in ("semantic_search", "precision_search"):
            self.assertIn(("route_question", search), found)
            self.assertIn((search, "write_answer"), found)
        self.assertIn(("read_chapter", "write_answer"), found)
        self.assertIn(("write_answer", "check_answer"), found)
        self.assertEqual(edges(cards.CHAPTER_GRAPH), {("__start__", "condense"), ("condense", "write_card"), ("write_card", "verify"), ("verify", "__end__")})

    def test_one_call_per_chapter_then_one_for_the_book(self):
        prompts = [call.args[0] for call in self.asked.call_args_list]
        self.assertEqual(len(prompts), 3)
        self.assertIn("from Chapter 1 Rain", prompts[0])
        self.assertNotIn("orchard", prompts[0])
        self.assertIn("PART 2 SUMMARY (Chapter 2 Sun)", prompts[2])

    def test_long_chapter_is_combined_before_the_book(self):
        with patch.object(build, "CHARS_PER_CALL", 1600), patch.object(build, "SHORT_CHAPTER", 0), \
                patch.object(build, "ask", return_value="note") as asked:
            build.build_book("long", "book.txt", TEXT, "Long", "Nature")
        self.addCleanup(library.delete_book, "long")
        self.assertIn("consecutive parts of one chapter", asked.call_args_list[-2].args[0])
        self.assertIn("consecutive parts of one book", asked.call_args_list[-1].args[0])
        self.assertEqual([p["level"] for p in library.contents(["long"])], ["book", "chapter", "chapter"])

    def test_a_failed_book_leaves_nothing_behind(self):
        with patch.object(build, "ask", return_value="note"), patch.object(library, "add_vectors", side_effect=OSError), \
                self.assertRaises(OSError):
            build.build_book("broken", "book.txt", TEXT, "Broken", "Nature")
        self.assertIsNone(library.get_book("broken"))
        self.assertEqual(library.run("SELECT * FROM passages WHERE book = 'broken'"), [])

    def test_precision_search_finds_words_quotes_parts_and_pages(self):
        search = lambda *args, **kw: question.precision_search(self.state(*args, **kw))["hits"]
        self.assertIn("violet key", search("violet key")[0]["text"])
        self.assertIn("violet key", search('Find "key opens the cellar"')[0]["text"])
        self.assertEqual(search("harbour", parts=("Chapter 1 Rain",))[0]["chapter"], "Chapter 1 Rain")
        self.assertTrue(all(h["page"] == 1 for h in search("anything", page=1)))
        self.assertTrue(search('NEAR( OR "* AND?'))  # search operators in a question are harmless

    def test_a_named_chapter_brings_its_own_summary(self):
        hits = question.semantic_search(self.state("summarise it", parts=("Chapter 2 Sun",)))["hits"]
        self.assertEqual((hits[0]["kind"], hits[0]["chapter"]), ("summary", "Chapter 2 Sun"))
        self.assertTrue(any(h["kind"] == "original" and "orchard" in h["text"] for h in hits))

    def test_a_wrongly_chosen_chapter_does_not_hide_the_answer(self):
        for search in (question.precision_search, question.semantic_search):
            hits = search(self.state("violet key", parts=("Chapter 1 Rain",)))["hits"]
            self.assertTrue(any("violet key" in h["text"] for h in hits))

    def test_only_the_chosen_books_are_searched(self):
        for search in (question.precision_search, question.semantic_search):
            self.assertEqual({h["book"] for h in search(self.state("violet"))["hits"]}, {"weather"})
            self.assertEqual({h["book"] for h in search(self.state("violet", ("weather", "sea")))["hits"]}, {"weather", "sea"})

    def test_simultaneous_questions_do_not_mix(self):
        def search(i):
            word, book = (("harbour", "weather"), ("whale", "sea"))[i % 2]
            return all(word in h["text"] and h["book"] == book for h in library.search_words(word, 5, [book]))
        with ThreadPoolExecutor(12) as pool:
            self.assertTrue(all(pool.map(search, range(200))))

    def test_router_uses_the_contents_list(self):
        reply = {"route": "general", "parts": ["Weather | Chapter 2 Sun"] * 2, "page": None, "search": "sun"}
        with patch.object(question, "ask", return_value=reply) as asked:
            found = question.route_question(self.state("summarise chaptr 2"))
        self.assertIn("Weather | Chapter 2 Sun", asked.call_args.args[2]["properties"]["parts"]["items"]["enum"])
        self.assertEqual((found["route"], [p["chapter"] for p in found["parts"]]), ("semantic_search", ["Chapter 2 Sun"]))

    def test_a_part_includes_its_chapters(self):
        lines = [{"book": "b", "chapter": c} for c in ("Whole book", "Part One", "Habit 1", "Habit 2", "Part Two", "Habit 3", "Appendix A")]
        self.assertEqual(question.with_inner_chapters([lines[1], lines[2]], lines), lines[1:4])
        self.assertEqual(question.with_inner_chapters([lines[4]], lines), lines[4:6])
        self.assertEqual(question.with_inner_chapters([lines[0]], lines), lines[:1])

    def test_labels_name_the_book_when_there_are_several(self):
        for books, label in ((("sea",), "[Part 1]"), (("sea", "weather"), "[Sea, Part 1]")):
            state = self.state("whale", books)
            with patch.object(question, "ask", return_value="ok") as asked:
                question.write_answer({**state, "hits": library.search_words("whale", 1, ["sea"])})
            self.assertIn(label, asked.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
