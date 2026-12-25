"""Read an uploaded book file: its pages, its headings, and passages that know their page."""
from __future__ import annotations

import io
import posixpath
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import unquote
from xml.etree import ElementTree

from pypdf import PdfReader

TEXT_EXTENSIONS = {"txt", "md", "markdown"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {"pdf", "epub"}


class BookError(ValueError):
    """The uploaded file cannot be turned into readable text."""


@dataclass
class Book:
    unit: str         # what a "page" is called: Page (PDF), Section (EPUB) or Part (plain text)
    pages: list[str]  # page 1 is pages[0]; empty pages stay, so numbers match the PDF
    outline: list     # (level, page, title) from PDF bookmarks or EPUB files; level 0 is a chapter


def read_book(filename: str, data: bytes) -> Book:
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
    if ext in TEXT_EXTENSIONS:
        book = Book("Part", split_book(_decode_text(data), 3000), [])
    elif ext == "pdf":
        book = _read_pdf(data)
    elif ext == "epub":
        pages = _epub_pages(data)
        book = Book("Section", pages, [(0, i, page.split("\n")[0][:80]) for i, page in enumerate(pages, 1)])
    else:
        raise BookError("Unsupported file type. Upload a PDF, EPUB, TXT or Markdown book.")
    # Some PDFs yield broken characters that SQLite and Chroma refuse.
    book.pages = [page.replace("\x00", "").encode("utf-8", "ignore").decode().strip() for page in book.pages]
    if not any(book.pages):
        raise BookError("No readable text found. Scanned PDFs need OCR first.")
    return book


def split_book(text: str, limit: int) -> list[str]:
    """Cut text into pieces of at most limit characters, preferring paragraph breaks."""
    text = text.strip()
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n\n", 0, limit + 1)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit + 1)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks


_WORD_NUMBERS = "One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|Eleven|Twelve"
_NUMBER = rf"(?:\d+|[IVXLC]+|{_WORD_NUMBERS}|{_WORD_NUMBERS.upper()})"
_CHAPTER_WORDS = "Chapter|Part|Book|Habit|Lesson|Rule|Law|Principle|Unit|Act"
_HEADINGS = {
    "chapter": re.compile(
        rf"^[ \t#]*((?:(?:{_CHAPTER_WORDS}|{_CHAPTER_WORDS.upper()})[ \t]+{_NUMBER}|(?:Appendix|APPENDIX)[ \t]+[A-Z])"
        rf"(?:[ \t]*[:.–—-][^\n]{{0,80}}|[ \t]+[A-Z][^\n]{{0,80}})?)[ \t]*$", re.M),
    "section": re.compile(r"^[ \t#]*(\d{1,2}\.\d{1,2}[ \t]+[A-Z][^\n]{2,80})$", re.M),
}


def find_headings(book: Book, kind: str) -> list[tuple[int, int, str]]:
    """(page, offset, title) of every chapter or section. Bookmarks first, then heading-like lines."""
    depths = [depth for depth, _, _ in book.outline]
    chapter = next((d for d in sorted(set(depths)) if depths.count(d) >= 3), None)  # 1 or 2 are just the book's title
    if chapter is not None:
        return sorted((page, max(0, book.pages[page - 1].find(title)), title) for depth, page, title in book.outline
                      if (depth <= chapter if kind == "chapter" else depth == chapter + 1))
    # shortcut: headings are matched by wording ("Chapter 3", "2.1 Title"), use layout data when books need it.
    found, seen = [], set()
    for number, page in enumerate(book.pages, 1):
        matches = list(_HEADINGS[kind].finditer(page))
        keys = [tuple(re.findall(r"\w+", m[1].lower())[:2]) if kind == "chapter" else m[1].split()[0] for m in matches]
        # "Chapter 1, Chapter 2, ..." on one page is a contents list; "Part Four, Habit 7" is not
        contents = kind == "chapter" and len(keys) > 2 and len(set(keys)) > len({key[0] for key in keys})
        for i, (match, key) in enumerate(zip(matches, keys)):
            if contents and key not in keys[:i]:
                continue  # a title repeated below the contents list is the real chapter
            title = match[1].strip()
            if kind == "chapter" and len(title.split()) == 2:  # "Habit 3:" alone, with its name on the next line
                following = next((line.strip() for line in page[match.end():].splitlines() if line.strip()), "")
                if len(following) <= 80 and not _HEADINGS[kind].match(following):
                    title = f"{title} {following}".strip()
            if key not in seen:  # running page headers repeat the title
                seen.add(key)
                found.append((number, match.start(1), title))
    return found


def page_spans(book: Book, chapters: list, sections: list = ()) -> list[dict]:
    """Cut every page at its headings and label each stretch with its chapter and section."""
    headings = sorted([(p, o, "chapter", t) for p, o, t in chapters] + [(p, o, "section", t) for p, o, t in sections])
    spans, now = [], {"chapter": "", "section": ""}
    for number, page in enumerate(book.pages, 1):
        start = 0
        for _, offset, kind, title in [h for h in headings if h[0] == number]:
            spans.append({"page": number, "start": start, "end": offset, **now})
            now = {"chapter": title, "section": ""} if kind == "chapter" else {**now, "section": title}
            start = offset
        spans.append({"page": number, "start": start, "end": len(page), **now})
    return [span for span in spans if span["start"] < span["end"]]


def passages(book: Book, spans: list[dict]) -> list[dict]:
    """Original text in pieces of up to 1,000 characters, each with its page and text offset."""
    found = []
    for span in spans:
        page, position = book.pages[span["page"] - 1], span["start"]
        for text in split_book(page[span["start"]:span["end"]], 1000):
            position = page.index(text, position)
            found.append({"page": span["page"], "offset": position, "chapter": span["chapter"],
                          "section": span["section"], "text": text})
            position += len(text)
    return found


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _read_pdf(data: bytes) -> Book:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise BookError("This PDF is password-protected. Remove the password and upload it again.") from exc
        # the printed number at the foot often differs from the PDF page and would be cited by mistake
        pages = [re.sub(r"\n\s*\d{1,4}\s*$", "", page.extract_text() or "") for page in reader.pages]
        return Book("Page", pages, _pdf_outline(reader))
    except BookError:
        raise
    except Exception as exc:
        raise BookError("Could not read this PDF. It may be damaged.") from exc


def _pdf_outline(reader: PdfReader) -> list[tuple[int, int, str]]:
    entries = []

    def walk(items, level):
        for item in items:
            if isinstance(item, list):
                walk(item, level + 1)
            else:
                page = reader.get_destination_page_number(item)
                if page is not None and page >= 0 and item.title:
                    entries.append((level, page + 1, " ".join(item.title.split())))

    try:
        walk(reader.outline, 0)
    except Exception:
        return []  # broken bookmarks: fall back to heading-like lines
    return entries


class _HTMLText(HTMLParser):
    _SKIP = {"script", "style", "head"}
    _BREAKS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
               "section", "article", "blockquote", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip += 1
        elif tag in self._BREAKS:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in self._BREAKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag in self._BREAKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _visible_text(html: str) -> str:
    parser = _HTMLText()
    parser.feed(html)
    parser.close()
    lines = [re.sub(r"\s+", " ", line).strip() for line in "".join(parser.parts).splitlines()]
    return "\n".join(line for line in lines if line)


def _epub_pages(data: bytes) -> list[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
            rootfile = container.find(".//{*}rootfile")
            opf_path = rootfile.get("full-path") if rootfile is not None else None
            if not opf_path:
                raise BookError("Could not read this EPUB: the package file is missing.")

            package = ElementTree.fromstring(archive.read(opf_path))
            base = posixpath.dirname(opf_path)
            manifest = {
                item.get("id"): item.get("href")
                for item in package.findall(".//{*}manifest/{*}item")
            }
            names = set(archive.namelist())
            chapters = []
            for ref in package.findall(".//{*}spine/{*}itemref"):
                href = manifest.get(ref.get("idref"))
                if not href:
                    continue
                path = posixpath.normpath(posixpath.join(base, unquote(href.split("#")[0])))
                if path in names:
                    chapters.append(_visible_text(archive.read(path).decode("utf-8", errors="replace")))
            return [chapter for chapter in chapters if chapter]
    except BookError:
        raise
    except Exception as exc:
        raise BookError("Could not read this EPUB. It may be damaged or DRM-protected.") from exc
