from unittest.mock import patch

import pytest

from app.core.exceptions import BookError
from app.modules.books.parsing import (
    ParsedBook,
    _pdf_figures,
    find_headings,
    page_spans,
    passages,
    read_book,
    split_book,
)
from tests.files import make_epub, make_pdf, make_png


class TestReadBook:
    def test_txt_and_markdown(self):
        assert (read_book("book.txt", b"  Chapter one.\n\nIt was autumn.  ").pages) == (
            ["Chapter one.\n\nIt was autumn."]
        )
        assert (read_book("book.md", b"# Title\n\nText").pages) == (["# Title\n\nText"])

    def test_txt_utf16_and_windows_encoding(self):
        assert (read_book("a.txt", "Zoë".encode("utf-16")).pages) == (["Zoë"])
        assert (read_book("a.txt", "café".encode("cp1252")).pages) == (["café"])

    def test_empty_and_unsupported_files_are_rejected(self):
        with pytest.raises(BookError, match="Unsupported"):
            read_book("notes.docx", b"hello")
        with pytest.raises(BookError):
            read_book("note.txt", b"   ")
        with pytest.raises(BookError):
            read_book("no-extension", b"hello")

    def test_pdf(self):
        text = read_book("book.pdf", make_pdf("Hello bookSum PDF")).pages[0]
        assert "Hello bookSum PDF" in (text)
        with patch("pypdf.PageObject.extract_text", return_value="It ended in 1984.\n \n 54"):
            assert (read_book("book.pdf", make_pdf("x")).pages) == (["It ended in 1984."])  # no printed page number

    def test_damaged_pdf(self):
        with pytest.raises(BookError, match="Could not read this PDF"):
            read_book("book.pdf", b"%PDF-1.4 not really")
        with pytest.raises(BookError, match="No readable text"):
            read_book("book.pdf", make_pdf("   "))

    def test_epub_reads_spine_order_and_strips_markup(self):
        epub = make_epub(
            {
                "OEBPS/text/ch 2.xhtml": (
                    "<html><head><title>Hidden title</title><style>p{color:red}</style></head><body>"
                    "<h1>Second chapter</h1><p>First &amp; second&#8217;line.</p>"
                    "<script>alert('no')</script></body></html>"
                ),
                "OEBPS/text/ch1.xhtml": "<html><body><p>Opening line.</p></body></html>",
            },
            ["text/ch%202.xhtml", "text/ch1.xhtml"],
        )
        text = "\n".join(read_book("book.epub", epub).pages)
        assert text.index("Second chapter") < text.index("Opening line")
        assert "First & second\u2019line." in (text)
        for noise in ("Hidden title", "color:red", "alert"):
            assert noise not in (text)

    def test_epub_figures_know_their_place_and_caption(self):
        page = (
            '<p>Before.</p><img src="../img/map%201.png" alt="A map of the city"/><p>After.</p><img src="../img/dot.png"/>'
            '<img src="../img/drawing.svg"/><img src="../img/missing.png"/>'
        )
        epub = make_epub(
            {
                "OEBPS/text/1.xhtml": page,
                "OEBPS/img/map 1.png": make_png(200),
                "OEBPS/img/dot.png": make_png(9),
                "OEBPS/img/drawing.svg": "<svg onload='alert(1)'/>",
            },
            ["text/1.xhtml"],
        )
        book = read_book("book.epub", epub)
        assert (book.pages) == (["Before.\nAfter."])
        assert ([(f["page"], f["offset"], f["caption"], f["mime"]) for f in book.figures]) == (
            [(1, 7, "A map of the city", "image/png")]
        )

    def test_pdf_figures_skip_logos_and_find_captions(self):
        class Page:
            def __init__(self, *pictures):
                self.images = [type("Picture", (), {"data": data}) for data in pictures]

        logo, chart = make_png(100, "blue"), make_png(200)
        reader = type("Reader", (), {"pages": [Page(logo), Page(logo, chart), Page(b"broken")]})
        found = _pdf_figures(reader, ["One", "Text.\nFigure 2: The three circles\nMore", "Three"])
        assert ([(f["page"], f["caption"], f["data"]) for f in found]) == ([(2, "Figure 2: The three circles", chart)])

    def test_damaged_epub(self):
        with pytest.raises(BookError, match="Could not read this EPUB"):
            read_book("book.epub", b"not a zip")


class TestSplitBook:
    def test_short_text_is_one_piece(self):
        assert (split_book("  one small book  ", 100)) == (["one small book"])

    def test_long_text_keeps_every_word_within_limit(self):
        text = "\n\n".join(f"Paragraph {i} " + ("word " * 12).strip() + "." for i in range(12))
        chunks = split_book(text, 130)
        assert len(chunks) > 1
        assert all(len(chunk) <= 130 for chunk in chunks)
        assert ("".join("".join(chunks).split())) == ("".join(text.split()))

    def test_text_without_spaces_is_cut_at_limit(self):
        assert (split_book("x" * 25, 10)) == (["x" * 10, "x" * 10, "x" * 5])


class TestStructure:
    PAGES = [
        "Contents\nChapter 1 Rain\nChapter 2 Sun\nChapter 3 Fog",
        "Chapter 1 Rain\nIt rained.\n1.1 Clouds\nGrey ones.",
        "",
        "Chapter 1 Rain\nStill raining.\nChapter 2 Sun\nIt cleared. Chapter two of the war began.",
    ]

    def test_headings_skip_contents_page_and_running_headers(self):
        book = ParsedBook("Page", self.PAGES, [])
        assert ([(p, t) for p, _, t in find_headings(book, "chapter")]) == (
            [(2, "Chapter 1 Rain"), (4, "Chapter 2 Sun")]
        )
        assert ([(p, t) for p, _, t in find_headings(book, "section")]) == ([(2, "1.1 Clouds")])

    def test_bookmarks_win_over_wording(self):
        book = ParsedBook("Page", self.PAGES, [(0, 2, "Weather"), (1, 4, "Later"), (0, 3, "Gap"), (0, 4, "End")])
        assert (find_headings(book, "chapter")) == ([(2, 0, "Weather"), (3, 0, "Gap"), (4, 0, "End")])
        assert (find_headings(book, "section")) == ([(4, 0, "Later")])

    def test_a_lone_title_bookmark_does_not_hide_the_chapters(self):
        book = ParsedBook(
            "Page",
            [
                "Habit 2:\nBegin with the End in Mind\nText.",
                "As I said in\nHabit 2. The end matters.\nPart two: but no.",
                "Appendix A Notes",
            ],
            [(0, 1, "The Whole Book")],
        )
        assert ([(p, t) for p, _, t in find_headings(book, "chapter")]) == (
            [(1, "Habit 2: Begin with the End in Mind"), (3, "Appendix A Notes")]
        )

    def test_chapter_one_below_the_contents_list(self):
        book = ParsedBook("Part", ["Chapter 1 Rain\nChapter 2 Sun\n\nChapter 1 Rain\nIt rained."], [])
        assert ([(p, o) for p, o, _ in find_headings(book, "chapter")]) == ([(1, 30)])

    def test_a_repeated_title_is_not_a_contents_list(self):
        book = ParsedBook("Page", ["Part Four -- RENEWAL\nHabit 7: Sharpen the Saw\nHabit 7 \nis about renewal."], [])
        assert ([t for _, _, t in find_headings(book, "chapter")]) == (
            ["Part Four -- RENEWAL", "Habit 7: Sharpen the Saw"]
        )

    def test_passages_know_page_offset_chapter_and_section(self):
        book = ParsedBook("Page", self.PAGES, [])
        found = passages(book, page_spans(book, find_headings(book, "chapter"), find_headings(book, "section")))
        for p in found:
            assert (book.pages[p["page"] - 1][p["offset"] : p["offset"] + len(p["text"])]) == (p["text"])
        cleared = next(p for p in found if "It cleared" in p["text"])
        assert ((cleared["page"], cleared["chapter"], cleared["section"])) == ((4, "Chapter 2 Sun", ""))
        clouds = next(p for p in found if "Grey" in p["text"])
        assert ((clouds["page"], clouds["chapter"], clouds["section"])) == ((2, "Chapter 1 Rain", "1.1 Clouds"))
