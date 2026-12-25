"""The saved library: book details and exact words in SQLite, meaning (embeddings) in Chroma. Both live in data/."""
from __future__ import annotations

import os
import sqlite3
import time
from contextlib import closing

import chromadb
from chromadb.config import Settings

DATA_DIR = os.environ.get("BOOKSUM_DATA") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)
VECTORS = chromadb.PersistentClient(os.path.join(DATA_DIR, "chroma"), Settings(anonymized_telemetry=False)) \
    .get_or_create_collection("library")

TABLES = """
CREATE TABLE IF NOT EXISTS books (id TEXT PRIMARY KEY, title TEXT, shelf TEXT, unit TEXT, pages INT, seconds REAL, added REAL);
CREATE TABLE IF NOT EXISTS summaries (book TEXT, level TEXT, chapter TEXT, page INT, last_page INT, text TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(text, book UNINDEXED, page UNINDEXED, offset UNINDEXED,
    chapter UNINDEXED, section UNINDEXED, tokenize='porter unicode61');
"""


def run(sql: str, values=(), many: bool = False) -> list[dict]:
    """One statement on its own connection, so simultaneous questions cannot mix up their rows."""
    with closing(sqlite3.connect(os.path.join(DATA_DIR, "library.db"), timeout=30)) as db, db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in (db.executemany if many else db.execute)(sql, values)]


with closing(sqlite3.connect(os.path.join(DATA_DIR, "library.db"))) as _db:
    _db.executescript(TABLES)


def marks(values) -> str:
    return ",".join("?" * len(values))


# ---- Books and shelves ----

def list_books() -> list[dict]:
    return run("SELECT * FROM books ORDER BY shelf COLLATE NOCASE, added")


def get_book(book: str) -> dict | None:
    """One book with its summary and its chapter summaries."""
    if not (found := run("SELECT * FROM books WHERE id = ?", [book])):
        return None
    notes = run("SELECT * FROM summaries WHERE book = ? ORDER BY rowid", [book])
    return {**found[0], "summary": next(n["text"] for n in notes if n["level"] == "book"),
            "chapters": [n for n in notes if n["level"] == "chapter" and n["chapter"]]}


def save_book(book: str, title: str, shelf: str, unit: str, pages: int, seconds: float) -> None:
    """Saved last: a book is only in the library once this row exists."""
    run("INSERT INTO books VALUES (?, ?, ?, ?, ?, ?, ?)", [book, title, shelf, unit, pages, seconds, time.time()])


def move_book(book: str, shelf: str) -> None:
    run("UPDATE books SET shelf = ? WHERE id = ?", [shelf, book])


def delete_book(book: str) -> None:
    for table, column in (("books", "id"), ("summaries", "book"), ("passages", "book")):
        run(f"DELETE FROM {table} WHERE {column} = ?", [book])
    VECTORS.delete(where={"book": book})


# ---- Writing the two indexes ----

def add_summaries(book: str, summaries: list[dict]) -> None:
    run("INSERT INTO summaries VALUES (:book, :level, :chapter, :first_page, :last_page, :text)",
        [{**s, "book": book} for s in summaries], many=True)


def add_vectors(book: str, rows: list[dict]) -> None:
    """Chroma embeds every text on this Mac and stores it with its source."""
    # shortcut: the built-in embedder reads about the first 200 words of a text and is best in English,
    # swap in a multilingual model when other languages matter.
    for start in range(0, len(rows), 1000):
        batch = rows[start:start + 1000]
        VECTORS.add(ids=[f"{book}-{start + i}" for i in range(len(batch))], documents=[r["text"] for r in batch],
                    metadatas=[{"book": book, **{k: r[k] for k in ("kind", "chapter", "page", "last_page")}} for r in batch])


def add_passages(book: str, passages: list[dict]) -> None:
    run("INSERT INTO passages VALUES (:text, :book, :page, :offset, :chapter, :section)",
        [{**p, "book": book} for p in passages], many=True)


# ---- Searching. `parts` are rows from contents(); empty means the whole selection ----

def contents(books: list[str]) -> list[dict]:
    """The contents list of the chosen books: each book, then its chapters."""
    return run(f"SELECT s.* FROM summaries s JOIN books b ON b.id = s.book WHERE s.book IN ({marks(books)}) AND "
               "(level = 'book' OR (level = 'chapter' AND chapter != '')) ORDER BY b.added, s.rowid", books)


def search_meaning(text: str, kind: str, count: int, books: list[str], parts=()) -> list[dict]:
    places = [{"$and": [{"book": p["book"]}, {"chapter": p["chapter"]}]} if p["level"] == "chapter" else {"book": p["book"]}
              for p in parts] or [{"book": {"$in": books}}]
    found = VECTORS.query(query_texts=[text], n_results=count,
                          where={"$and": [{"kind": kind}, {"$or": places} if len(places) > 1 else places[0]]})
    return [{**source, "text": text} for text, source in zip(found["documents"][0], found["metadatas"][0])]


def search_words(match: str, count: int, books: list[str], parts=(), order: str = "rank") -> list[dict]:
    """Passages that contain the words. `match` is an FTS5 query, `order` is rank or rowid (reading order)."""
    return _passages("passages MATCH ?", [match], count, books, parts, order)


def read_page(page: int, books: list[str]) -> list[dict]:
    return _passages("page = ?", [page], 12, books, (), "rowid")


def _passages(where: str, values: list, count: int, books: list[str], parts, order: str) -> list[dict]:
    if parts:
        places = ["(book = ? AND chapter = ?)" if p["level"] == "chapter" else "book = ?" for p in parts]
        where += f" AND ({' OR '.join(places)})"
        values = values + [v for p in parts for v in ([p["book"], p["chapter"]] if p["level"] == "chapter" else [p["book"]])]
    rows = run(f"SELECT * FROM passages WHERE {where} AND book IN ({marks(books)}) ORDER BY {order} LIMIT {count}", values + books)
    return [{**row, "kind": "original", "last_page": row["page"]} for row in rows]
