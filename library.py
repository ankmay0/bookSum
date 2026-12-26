"""The saved library: book details and exact words in SQLite, meaning (embeddings) in Chroma. Both live in data/."""
from __future__ import annotations

import json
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
CREATE TABLE IF NOT EXISTS cards (book TEXT, number INT, chapter TEXT, first_row INT, last_row INT, page INT, last_page INT, card TEXT,
    condensed TEXT, card_words INT, condensed_words INT, source_words INT, done INT DEFAULT 0, ticked TEXT DEFAULT '[]', PRIMARY KEY (book, number));
CREATE TABLE IF NOT EXISTS overviews (book TEXT PRIMARY KEY, author TEXT, paragraph TEXT, ideas TEXT);
CREATE TABLE IF NOT EXISTS figures (id INTEGER PRIMARY KEY, book TEXT, page INT, offset INT, caption TEXT, mime TEXT, data BLOB);
"""


def run(sql: str, values=(), many: bool = False) -> list[dict]:
    """One statement on its own connection, so simultaneous questions cannot mix up their rows."""
    with closing(sqlite3.connect(os.path.join(DATA_DIR, "library.db"), timeout=30)) as db, db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in (db.executemany if many else db.execute)(sql, values)]


with closing(sqlite3.connect(os.path.join(DATA_DIR, "library.db"))) as _db:
    _db.executescript(TABLES)


MINUTES = "MAX(1, ROUND(c.card_words / 200.0))"  # reading time of a card at 200 words a minute


def marks(values) -> str:
    return ",".join("?" * len(values))


# ---- Books and shelves ----

def list_books() -> list[dict]:
    """Every book, with its author and reading progress once it has cards."""
    return run("SELECT b.*, o.author, o.book IS NOT NULL AS cards_ready, COUNT(c.number) AS cards, COALESCE(SUM(c.done), 0) AS cards_done, "
               f"COALESCE(SUM({MINUTES}), 0) AS minutes FROM books b LEFT JOIN overviews o ON o.book = b.id "
               "LEFT JOIN cards c ON c.book = b.id GROUP BY b.id ORDER BY b.shelf COLLATE NOCASE, b.added")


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
    for table, column in (("books", "id"), *((name, "book") for name in ("summaries", "passages", "cards", "overviews", "figures"))):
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


def add_figures(book: str, figures: list[dict]) -> None:
    run("INSERT INTO figures (book, page, offset, caption, mime, data) VALUES (:book, :page, :offset, :caption, :mime, :data)",
        [{**f, "book": book} for f in figures], many=True)


# ---- Reader cards ----

def passages_of(book: str, first_row: int = 0, last_row: int = 2**62) -> list[dict]:
    """The original text in reading order."""
    return run("SELECT rowid, page, offset, chapter, section, text FROM passages WHERE rowid BETWEEN ? AND ? AND book = ? ORDER BY rowid",
               [first_row, last_row, book])


def save_card(book: str, number: int, chapter: str, rows: list[dict], card: dict, condensed: list, card_words: int, condensed_words: int) -> None:
    """Nothing is saved when the book was removed meanwhile."""
    run("INSERT OR REPLACE INTO cards SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '[]' WHERE EXISTS (SELECT 1 FROM books WHERE id = ?)",
        [book, number, chapter, rows[0]["rowid"], rows[-1]["rowid"], rows[0]["page"], rows[-1]["page"], json.dumps(card, ensure_ascii=False),
         json.dumps(condensed, ensure_ascii=False), card_words, condensed_words, sum(len(row["text"].split()) for row in rows), book])


def save_overview(book: str, author: str, paragraph: str, ideas: list[str]) -> None:
    """Saved last: a book has all its cards once this row exists."""
    run("INSERT OR REPLACE INTO overviews SELECT ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM books WHERE id = ?)",
        [book, author, paragraph, json.dumps(ideas, ensure_ascii=False), book])


def get_overview(book: str) -> dict | None:
    found = run("SELECT author, paragraph, ideas FROM overviews WHERE book = ?", [book])
    return {**found[0], "ideas": json.loads(found[0]["ideas"])} if found else None


def list_cards(book: str) -> list[dict]:
    return run(f"SELECT number, chapter, page, last_page, done, {MINUTES} AS minutes FROM cards c WHERE book = ? ORDER BY number", [book])


def get_card(book: str, number: int) -> dict | None:
    """One chapter at all three depths: the card, the condensed text and the original passages, with the book's own figures."""
    if not (found := run(f"SELECT *, {MINUTES} AS minutes FROM cards c WHERE book = ? AND number = ?", [book, number])):
        return None
    card = found[0]
    source = passages_of(book, card["first_row"], card["last_row"])
    places = [(row["page"], row["offset"]) for row in source]
    following = passages_of(book, card["last_row"] + 1)[:1]
    end = (following[0]["page"], following[0]["offset"]) if following else (2**62, 0)
    figures = [{"id": f["id"], "caption": f["caption"], "page": f["page"],
                "number": max(1, sum(place <= (f["page"], f["offset"]) for place in places))}
               for f in run("SELECT id, caption, page, offset FROM figures WHERE book = ? ORDER BY page, offset", [book])
               if places[0] <= (f["page"], f["offset"]) < end]
    return {**card, **{key: json.loads(card[key]) for key in ("card", "condensed", "ticked")}, "figures": figures,
            "source": [{"page": row["page"], "text": row["text"]} for row in source]}


def save_progress(book: str, number: int, done: bool, ticked: list[int]) -> None:
    run("UPDATE cards SET done = ?, ticked = ? WHERE book = ? AND number = ?", [done, json.dumps(ticked), book, number])


def get_figure(figure: str) -> dict | None:
    return next(iter(run("SELECT mime, data FROM figures WHERE id = ?", [figure])), None)


def quote_of_the_day(day: int) -> dict | None:
    """The next checked quote every day, from all books."""
    where = ("FROM cards c JOIN books b ON b.id = c.book WHERE json_extract(c.card, '$.quote.text') IS NOT NULL "
             "AND c.chapter NOT LIKE 'Appendix%'")  # lists in an appendix often say the opposite of the book
    count = run(f"SELECT COUNT(*) AS n {where}")[0]["n"]
    return run("SELECT json_extract(c.card, '$.quote.text') AS text, json_extract(c.card, '$.quote.number') AS place, c.book, c.number, "
               f"c.chapter, b.title {where} ORDER BY b.added, c.number LIMIT 1 OFFSET ?", [day * 7 % count])[0] if count else None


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
