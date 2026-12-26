"""Copy the library of the first version (one SQLite file) into this one, with cards and progress. Running it twice is safe.

docker compose run --rm -v /path/to/copy/library.db:/old.db:ro -v ./scripts:/scripts:ro app python /scripts/import_library.py /old.db <reader id>
"""

import json
import sqlite3
import sys
from datetime import UTC, datetime
from uuid import UUID

from app.databases.postgres import session_scope
from app.modules.books.models import Book, OutboxEvent, Passage, Summary
from app.modules.reader.models import Card, Overview
from app.modules.reader.schemas import CardDraft
from app.shared.enums import OutboxKind

DROP = {"book", "first_row", "last_row", "rowid"}


def main(path: str, owner: UUID) -> None:
    old = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    old.row_factory = sqlite3.Row

    def rows(table: str, book: str) -> list[dict]:
        found = old.execute(f"SELECT rowid, * FROM {table} WHERE book = ? ORDER BY rowid", (book,))
        return [dict(row) for row in found]

    def values(row: dict) -> dict:
        return {key: value for key, value in row.items() if key not in DROP}

    for book in map(dict, old.execute("SELECT * FROM books ORDER BY added")):
        key, book_id = book["id"], UUID(book["id"])
        with session_scope() as session:
            if session.get(Book, book_id):
                print(f"already there: {book['title']}")
                continue
            details = {name: book[name] for name in ("title", "shelf", "unit", "pages", "seconds")}
            added = datetime.fromtimestamp(book["added"], UTC)
            # the first version kept neither the file nor its full hash
            session.add(
                Book(id=book_id, owner_id=owner, file_hash=key, filename="", created_at=added, ready=True, **details)
            )
            session.flush()
            for position, row in enumerate(rows("summaries", key), 1):
                session.add(Summary(book_id=book_id, position=position, **values(row)))
            passages = rows("passages", key)
            for position, row in enumerate(passages, 1):
                session.add(Passage(book_id=book_id, position=position, **values(row)))
            place = {row["rowid"]: position for position, row in enumerate(passages, 1)}
            cards = rows("cards", key)
            for row in cards:
                ticked, done = json.loads(row["ticked"]), bool(row["done"])
                row |= {"card": json.loads(row["card"]), "condensed": json.loads(row["condensed"])}
                row |= {"first_position": place[row["first_row"]], "last_position": place[row["last_row"]]}
                draft = CardDraft.model_validate(row).model_dump()
                session.add(Card(owner_id=owner, book_id=book_id, done=done, ticked=ticked, **draft))
            for row in rows("overviews", key):
                session.add(Overview(book_id=book_id, **{**values(row), "ideas": json.loads(row["ideas"])}))
            for kind in (OutboxKind.SUMMARIES, OutboxKind.PASSAGES):  # the worker fills Qdrant
                session.add(OutboxEvent(kind=kind, book_id=book_id))
            session.commit()
            pictures = len(rows("figures", key))
        note = f", {pictures} pictures left out: add the book again to get them" if pictures else ""
        print(f"copied: {book['title']}, {len(passages)} passages, {len(cards)} cards{note}")


main(sys.argv[1], UUID(sys.argv[2]))
