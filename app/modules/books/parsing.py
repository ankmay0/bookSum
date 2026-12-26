"""Read an uploaded book file: its pages, its headings, and passages that know their page."""

import io
import logging
import posixpath
import re
import zipfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import TypedDict
from urllib.parse import unquote

from defusedxml import ElementTree
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import Destination

from app.core.exceptions import BookError

log = logging.getLogger(__name__)

TEXT_EXTENSIONS = {"txt", "md", "markdown"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {"pdf", "epub"}


class Figure(TypedDict):
    page: int
    offset: int
    caption: str
    mime: str
    data: bytes


class Span(TypedDict):
    """A stretch of one page, and the chapter and section it belongs to."""

    page: int
    start: int
    end: int
    chapter: str
    section: str


class PassageText(TypedDict):
    page: int
    offset: int
    chapter: str
    section: str
    text: str


Heading = tuple[int, int, str]  # page, offset, title


@dataclass
class ParsedBook:
    unit: str  # what a "page" is called: Page (PDF), Section (EPUB) or Part (plain text)
    pages: list[str]  # page 1 is pages[0]; empty pages stay, so numbers match the PDF
    outline: list[tuple[int, int, str]]  # (level, page, title) from PDF bookmarks or EPUB files; level 0 is a chapter
    figures: list[Figure] = field(default_factory=list)


def read_book(filename: str, data: bytes) -> ParsedBook:
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
    if ext in TEXT_EXTENSIONS:
        book = ParsedBook("Part", split_book(_decode_text(data), 3000), [])
    elif ext == "pdf":
        book = _read_pdf(data)
    elif ext == "epub":
        pages, figures = _epub_pages(data)
        book = ParsedBook(
            "Section", pages, [(0, i, page.split("\n")[0][:80]) for i, page in enumerate(pages, 1)], figures
        )
    else:
        raise BookError("Unsupported file type. Upload a PDF, EPUB, TXT or Markdown book.")
    # Some PDFs yield broken characters that databases refuse.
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
        rf"(?:[ \t]*[:.–—-][^\n]{{0,80}}|[ \t]+[A-Z][^\n]{{0,80}})?)[ \t]*$",
        re.M,
    ),
    "section": re.compile(r"^[ \t#]*(\d{1,2}\.\d{1,2}[ \t]+[A-Z][^\n]{2,80})$", re.M),
}


def find_headings(book: ParsedBook, kind: str) -> list[Heading]:
    """(page, offset, title) of every chapter or section. Bookmarks first, then heading-like lines."""
    depths = [depth for depth, _, _ in book.outline]
    chapter = next((d for d in sorted(set(depths)) if depths.count(d) >= 3), None)  # 1 or 2 are just the book's title
    if chapter is not None:
        return sorted(
            (page, max(0, book.pages[page - 1].find(title)), title)
            for depth, page, title in book.outline
            if (depth <= chapter if kind == "chapter" else depth == chapter + 1)
        )
    # shortcut: headings are matched by wording ("Chapter 3", "2.1 Title"), use layout data when books need it.
    found, seen = [], set()
    for number, page in enumerate(book.pages, 1):
        matches = list(_HEADINGS[kind].finditer(page))
        keys = [tuple(re.findall(r"\w+", m[1].lower())[:2]) if kind == "chapter" else m[1].split()[0] for m in matches]
        # "Chapter 1, Chapter 2, ..." on one page is a contents list; "Part Four, Habit 7" is not
        contents = kind == "chapter" and len(keys) > 2 and len(set(keys)) > len({key[0] for key in keys})
        for i, (match, key) in enumerate(zip(matches, keys, strict=True)):
            if contents and key not in keys[:i]:
                continue  # a title repeated below the contents list is the real chapter
            title = match[1].strip()
            if kind == "chapter" and len(title.split()) == 2:  # "Habit 3:" alone, with its name on the next line
                following = next((line.strip() for line in page[match.end() :].splitlines() if line.strip()), "")
                if len(following) <= 80 and not _HEADINGS[kind].match(following):
                    title = f"{title} {following}".strip()
            if key not in seen:  # running page headers repeat the title
                seen.add(key)
                found.append((number, match.start(1), title))
    return found


def page_spans(book: ParsedBook, chapters: Sequence[Heading], sections: Sequence[Heading] = ()) -> list[Span]:
    """Cut every page at its headings and label each stretch with its chapter and section."""
    headings = sorted([(p, o, "chapter", t) for p, o, t in chapters] + [(p, o, "section", t) for p, o, t in sections])
    spans: list[Span] = []
    chapter = section = ""
    for number, page in enumerate(book.pages, 1):
        start = 0
        for _, offset, kind, title in [h for h in headings if h[0] == number]:
            spans.append({"page": number, "start": start, "end": offset, "chapter": chapter, "section": section})
            chapter, section = (title, "") if kind == "chapter" else (chapter, title)
            start = offset
        spans.append({"page": number, "start": start, "end": len(page), "chapter": chapter, "section": section})
    return [span for span in spans if span["start"] < span["end"]]


def passages(book: ParsedBook, spans: list[Span]) -> list[PassageText]:
    """Original text in pieces of up to 1,000 characters, each with its page and text offset."""
    found: list[PassageText] = []
    for span in spans:
        page, position = book.pages[span["page"] - 1], span["start"]
        for text in split_book(page[span["start"] : span["end"]], 1000):
            position = page.index(text, position)
            found.append(
                {
                    "page": span["page"],
                    "offset": position,
                    "chapter": span["chapter"],
                    "section": span["section"],
                    "text": text,
                }
            )
            position += len(text)
    return found


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _read_pdf(data: bytes) -> ParsedBook:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise BookError("This PDF is password-protected. Remove the password and upload it again.") from exc
        # the printed number at the foot often differs from the PDF page and would be cited by mistake
        pages = [re.sub(r"\n\s*\d{1,4}\s*$", "", page.extract_text() or "") for page in reader.pages]
        return ParsedBook("Page", pages, _pdf_outline(reader), _pdf_figures(reader, pages))
    except BookError:
        raise
    except Exception as exc:
        raise BookError("Could not read this PDF. It may be damaged.") from exc


def _figure(data: bytes, page: int, offset: int, caption: str) -> list[Figure]:
    """A picture that browsers can show and that is big enough to be a figure, not an icon or a line."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format in ("PNG", "JPEG", "GIF", "WEBP") and min(image.size) >= 80:
                return [
                    {"page": page, "offset": offset, "caption": caption, "mime": Image.MIME[image.format], "data": data}
                ]
    except Exception:  # a damaged picture should not stop the book
        log.info("Left out a damaged picture on page %s", page)
    return []


_CAPTION = re.compile(r"^[ \t]*((?:Figure|Fig\.|Illustration|Diagram|Table|Exhibit)\s*\d[^\n]{0,160})", re.M | re.I)


def _pdf_figures(reader: PdfReader, pages: list[str]) -> list[Figure]:
    # shortcut: only pictures are found. Diagrams drawn with lines and text need the page rendered as an image.
    found = []
    for number, page in enumerate(reader.pages, 1):
        caption = _CAPTION.search(pages[number - 1])
        try:
            for image in page.images:
                found += _figure(
                    image.data or b"",
                    page=number,
                    offset=caption.start() if caption else 0,
                    caption=caption[1].strip() if caption else "",
                )
        except Exception:  # the same here
            log.info("Left out the pictures of page %s", number)
    seen = Counter(figure["data"] for figure in found)
    found = [figure for figure in found if seen[figure["data"]] == 1]  # a logo on every page is not a figure
    if len({figure["page"] for figure in found}) > len(pages) / 2:  # scanned: keep only what the book calls a figure
        found = [figure for figure in found if figure["caption"]]
    return found


def _pdf_outline(reader: PdfReader) -> list[tuple[int, int, str]]:
    entries = []

    def walk(items: list[Destination | list], level: int) -> None:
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


IMAGE_MARK = "\ue000"  # stands where a picture was; no book uses this character


class _HTMLText(HTMLParser):
    _SKIP = {"script", "style", "head"}
    _BREAKS = {
        "p",
        "div",
        "br",
        "li",
        "tr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "section",
        "article",
        "blockquote",
        "hr",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.images: list[dict[str, str | None]] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self._skip += 1
        elif tag in self._BREAKS:
            self.parts.append("\n")
        elif tag == "img" and not self._skip:
            self.parts.append(f"\n{IMAGE_MARK}{len(self.images)}\n")
            self.images.append(dict(attrs))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            self.handle_starttag(tag, attrs)
        elif tag in self._BREAKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag in self._BREAKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def _visible_text(html: str) -> tuple[str, list[tuple[int, str, str]]]:
    """The readable text, and (offset, file, caption) of every picture in it."""
    parser = _HTMLText()
    parser.feed(html)
    parser.close()
    lines = [re.sub(r"\s+", " ", line).strip() for line in "".join(parser.parts).splitlines()]
    kept, images = "", []
    for line in filter(None, lines):
        if line.startswith(IMAGE_MARK):
            image = parser.images[int(line[1:])]
            caption = " ".join((image.get("alt") or "").split())
            images.append(
                (len(kept), image.get("src") or "", caption if " " in caption else "")
            )  # one word is mostly "image" or a file name
        else:
            kept += ("\n" if kept else "") + line
    return kept, images


def _epub_pages(data: bytes) -> tuple[list[str], list[Figure]]:
    """The text of every file in reading order, and the figures in them."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
            rootfile = container.find(".//{*}rootfile")
            opf_path = rootfile.get("full-path") if rootfile is not None else None
            if not opf_path:
                raise BookError("Could not read this EPUB: the package file is missing.")

            package = ElementTree.fromstring(archive.read(opf_path))
            base = posixpath.dirname(opf_path)
            manifest = {item.get("id"): item.get("href") for item in package.findall(".//{*}manifest/{*}item")}
            names = set(archive.namelist())
            chapters, figures = [], []
            for ref in package.findall(".//{*}spine/{*}itemref"):
                href = manifest.get(ref.get("idref"))
                if not href:
                    continue
                path = posixpath.normpath(posixpath.join(base, unquote(href.split("#")[0])))
                if path not in names:
                    continue
                text, images = _visible_text(archive.read(path).decode("utf-8", errors="replace"))
                if not text:
                    continue  # a cover, for example
                chapters.append(text)
                for offset, source, caption in images:
                    picture = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(source)))
                    if picture in names:
                        figures += _figure(archive.read(picture), page=len(chapters), offset=offset, caption=caption)
            return chapters, figures
    except BookError:
        raise
    except Exception as exc:
        raise BookError("Could not read this EPUB. It may be damaged or DRM-protected.") from exc
