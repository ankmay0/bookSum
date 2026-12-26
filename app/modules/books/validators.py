"""Checks on an upload, before anything is stored."""

import re
from pathlib import PurePosixPath

from app.core.exceptions import InvalidInputError
from app.modules.books.parsing import SUPPORTED_EXTENSIONS, TEXT_EXTENSIONS

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
DEFAULT_SHELF = "My books"
STARTS_WITH = {"pdf": b"%PDF-", "epub": b"PK\x03\x04"}
MIME = {"pdf": "application/pdf", "epub": "application/epub+zip"}


def file_name(raw: str | None) -> str:
    return PurePosixPath((raw or "").replace("\\", "/")).name.strip()[:200] or "book.txt"


def extension(name: str) -> str:
    return PurePosixPath(name).suffix.lstrip(".").lower()


def check_file(name: str, data: bytes) -> None:
    """The type must be one we read, and the content must really be that type."""
    kind = extension(name)
    if kind not in SUPPORTED_EXTENSIONS:
        raise InvalidInputError("Unsupported file type. Upload a PDF, EPUB, TXT or Markdown book.")
    if not data:
        raise InvalidInputError("This file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise InvalidInputError("That file is over 25 MB. Try a smaller edition.")
    # a PDF may have a few stray bytes before its mark
    if kind not in TEXT_EXTENSIONS and STARTS_WITH[kind] not in data[:1024]:
        raise InvalidInputError(f"This file is not a real {kind.upper()}.")


def title_of(name: str) -> str:
    stem = PurePosixPath(name).stem.replace("_", " ")
    return re.sub(r"\s*\(\d+\)$", "", stem).strip() or name


def shelf_name(text: str | None) -> str:
    return " ".join((text or "").split())[:60] or DEFAULT_SHELF
