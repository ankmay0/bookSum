import io
import unittest
import zipfile
from unittest.mock import patch

from PIL import Image

from books import Book, BookError, _pdf_figures, find_headings, page_spans, passages, read_book, split_book


def make_pdf(text: str) -> bytes:
    """Smallest Helvetica one-page PDF that carries a line of text."""
    stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def make_png(size: int, colour: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (size, size), colour).save(out, "PNG")
    return out.getvalue()


def make_epub(chapter_files: dict[str, str | bytes], spine: list[str]) -> bytes:
    manifest = "".join(
        f'<item id="id{i}" href="{href}" media-type="application/xhtml+xml"/>'
        for i, href in enumerate(spine)
    )
    refs = "".join(f'<itemref idref="id{i}"/>' for i in range(len(spine)))
    package = (
        '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        f"<metadata/><manifest>{manifest}</manifest><spine>{refs}</spine></package>"
    )
    container = (
        '<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", container)
        archive.writestr("OEBPS/content.opf", package)
        for name, html in chapter_files.items():
            archive.writestr(name, html)
    return buffer.getvalue()


class ReadBookTests(unittest.TestCase):
    def test_txt_and_markdown(self):
        self.assertEqual(read_book("book.txt", "  Chapter one.\n\nIt was autumn.  ".encode()).pages, ["Chapter one.\n\nIt was autumn."])
        self.assertEqual(read_book("book.md", b"# Title\n\nText").pages, ["# Title\n\nText"])

    def test_txt_utf16_and_windows_encoding(self):
        self.assertEqual(read_book("a.txt", "Zoë".encode("utf-16")).pages, ["Zoë"])
        self.assertEqual(read_book("a.txt", "café".encode("cp1252")).pages, ["café"])

    def test_empty_and_unsupported_files_are_rejected(self):
        with self.assertRaisesRegex(BookError, "Unsupported"):
            read_book("notes.docx", b"hello")
        with self.assertRaises(BookError):
            read_book("note.txt", b"   ")
        with self.assertRaises(BookError):
            read_book("no-extension", b"hello")

    def test_pdf(self):
        text = read_book("book.pdf", make_pdf("Hello bookSum PDF")).pages[0]
        self.assertIn("Hello bookSum PDF", text)
        with patch("pypdf.PageObject.extract_text", return_value="It ended in 1984.\n \n 54"):
            self.assertEqual(read_book("book.pdf", make_pdf("x")).pages, ["It ended in 1984."])  # no printed page number

    def test_damaged_pdf(self):
        with self.assertRaisesRegex(BookError, "Could not read this PDF"):
            read_book("book.pdf", b"%PDF-1.4 not really")
        with self.assertRaisesRegex(BookError, "No readable text"):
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
        self.assertLess(text.index("Second chapter"), text.index("Opening line"))
        self.assertIn("First & second\u2019line.", text)
        for noise in ("Hidden title", "color:red", "alert"):
            self.assertNotIn(noise, text)

    def test_epub_figures_know_their_place_and_caption(self):
        page = ('<p>Before.</p><img src="../img/map%201.png" alt="A map of the city"/><p>After.</p><img src="../img/dot.png"/>'
                '<img src="../img/drawing.svg"/><img src="../img/missing.png"/>')
        epub = make_epub({"OEBPS/text/1.xhtml": page, "OEBPS/img/map 1.png": make_png(200), "OEBPS/img/dot.png": make_png(9),
                          "OEBPS/img/drawing.svg": "<svg onload='alert(1)'/>"}, ["text/1.xhtml"])
        book = read_book("book.epub", epub)
        self.assertEqual(book.pages, ["Before.\nAfter."])
        self.assertEqual([(f["page"], f["offset"], f["caption"], f["mime"]) for f in book.figures], [(1, 7, "A map of the city", "image/png")])

    def test_pdf_figures_skip_logos_and_find_captions(self):
        class Page:
            def __init__(self, *pictures):
                self.images = [type("Picture", (), {"data": data}) for data in pictures]
        logo, chart = make_png(100, "blue"), make_png(200)
        reader = type("Reader", (), {"pages": [Page(logo), Page(logo, chart), Page(b"broken")]})
        found = _pdf_figures(reader, ["One", "Text.\nFigure 2: The three circles\nMore", "Three"])
        self.assertEqual([(f["page"], f["caption"], f["data"]) for f in found], [(2, "Figure 2: The three circles", chart)])

    def test_damaged_epub(self):
        with self.assertRaisesRegex(BookError, "Could not read this EPUB"):
            read_book("book.epub", b"not a zip")


class SplitBookTests(unittest.TestCase):
    def test_short_text_is_one_piece(self):
        self.assertEqual(split_book("  one small book  ", 100), ["one small book"])

    def test_long_text_keeps_every_word_within_limit(self):
        text = "\n\n".join(f"Paragraph {i} " + ("word " * 12).strip() + "." for i in range(12))
        chunks = split_book(text, 130)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 130 for chunk in chunks))
        self.assertEqual("".join("".join(chunks).split()), "".join(text.split()))

    def test_text_without_spaces_is_cut_at_limit(self):
        self.assertEqual(split_book("x" * 25, 10), ["x" * 10, "x" * 10, "x" * 5])


class StructureTests(unittest.TestCase):
    PAGES = ["Contents\nChapter 1 Rain\nChapter 2 Sun\nChapter 3 Fog", "Chapter 1 Rain\nIt rained.\n1.1 Clouds\nGrey ones.",
             "", "Chapter 1 Rain\nStill raining.\nChapter 2 Sun\nIt cleared. Chapter two of the war began."]

    def test_headings_skip_contents_page_and_running_headers(self):
        book = Book("Page", self.PAGES, [])
        self.assertEqual([(p, t) for p, _, t in find_headings(book, "chapter")], [(2, "Chapter 1 Rain"), (4, "Chapter 2 Sun")])
        self.assertEqual([(p, t) for p, _, t in find_headings(book, "section")], [(2, "1.1 Clouds")])

    def test_bookmarks_win_over_wording(self):
        book = Book("Page", self.PAGES, [(0, 2, "Weather"), (1, 4, "Later"), (0, 3, "Gap"), (0, 4, "End")])
        self.assertEqual(find_headings(book, "chapter"), [(2, 0, "Weather"), (3, 0, "Gap"), (4, 0, "End")])
        self.assertEqual(find_headings(book, "section"), [(4, 0, "Later")])

    def test_a_lone_title_bookmark_does_not_hide_the_chapters(self):
        book = Book("Page", ["Habit 2:\nBegin with the End in Mind\nText.", "As I said in\nHabit 2. The end matters.\nPart two: but no.",
                             "Appendix A Notes"], [(0, 1, "The Whole Book")])
        self.assertEqual([(p, t) for p, _, t in find_headings(book, "chapter")],
                         [(1, "Habit 2: Begin with the End in Mind"), (3, "Appendix A Notes")])

    def test_chapter_one_below_the_contents_list(self):
        book = Book("Part", ["Chapter 1 Rain\nChapter 2 Sun\n\nChapter 1 Rain\nIt rained."], [])
        self.assertEqual([(p, o) for p, o, _ in find_headings(book, "chapter")], [(1, 30)])

    def test_a_repeated_title_is_not_a_contents_list(self):
        book = Book("Page", ["Part Four -- RENEWAL\nHabit 7: Sharpen the Saw\nHabit 7 \nis about renewal."], [])
        self.assertEqual(["Part Four -- RENEWAL", "Habit 7: Sharpen the Saw"], [t for _, _, t in find_headings(book, "chapter")])

    def test_passages_know_page_offset_chapter_and_section(self):
        book = Book("Page", self.PAGES, [])
        found = passages(book, page_spans(book, find_headings(book, "chapter"), find_headings(book, "section")))
        for p in found:
            self.assertEqual(book.pages[p["page"] - 1][p["offset"]:p["offset"] + len(p["text"])], p["text"])
        cleared = next(p for p in found if "It cleared" in p["text"])
        self.assertEqual((cleared["page"], cleared["chapter"], cleared["section"]), (4, "Chapter 2 Sun", ""))
        clouds = next(p for p in found if "Grey" in p["text"])
        self.assertEqual((clouds["page"], clouds["chapter"], clouds["section"]), (2, "Chapter 1 Rain", "1.1 Clouds"))


if __name__ == "__main__":
    unittest.main()
