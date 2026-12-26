"""The search by meaning: which texts are closest to a question. Always limited to the owner's own books."""

from collections.abc import Sequence
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchAny, MatchValue, PointStruct

from app.core.config import get_settings
from app.databases.qdrant import get_qdrant
from app.modules.books.models import Passage, Summary
from app.modules.books.schemas import SummaryOut
from app.providers.embeddings import embed

BATCH = 256


def _is(field: str, value: str) -> FieldCondition:
    return FieldCondition(key=field, match=MatchValue(value=value))


class VectorIndex:
    def __init__(self, client: QdrantClient, collection: str) -> None:
        self.client, self.collection = client, collection

    def replace(self, owner_id: UUID, book_id: UUID, kind: str, rows: Sequence[Summary | Passage]) -> None:
        """Safe to run twice: what the book had of this kind goes first, and every point has the UUID of its row."""
        self.delete(book_id, kind)
        for start in range(0, len(rows), BATCH):
            batch = rows[start : start + BATCH]
            about = {"owner_id": str(owner_id), "book_id": str(book_id), "kind": kind}
            points = [
                PointStruct(id=str(row.id), vector=vector, payload={**about, "chapter": row.chapter})
                for row, vector in zip(batch, embed([row.text for row in batch]), strict=True)
            ]
            self.client.upsert(self.collection, points, wait=True)

    def delete(self, book_id: UUID, kind: str | None = None) -> None:
        place = [_is("book_id", str(book_id))] + ([_is("kind", kind)] if kind else [])
        self.client.delete(self.collection, FilterSelector(filter=Filter(must=[*place])), wait=True)

    def search(
        self, text: str, kind: str, count: int, owner_id: UUID, books: Sequence[UUID], parts: Sequence[SummaryOut] = ()
    ) -> list[UUID]:
        """The ids of the closest texts, best first."""
        places = [
            Filter(
                must=[_is("book_id", str(p.book_id)), *([_is("chapter", p.chapter)] if p.level == "chapter" else [])]
            )
            for p in parts
        ]
        mine = [_is("owner_id", str(owner_id)), _is("kind", kind)]
        chosen = FieldCondition(key="book_id", match=MatchAny(any=[str(book) for book in books]))
        found = self.client.query_points(
            self.collection,
            query=embed([text])[0],
            query_filter=Filter(must=[*mine, chosen], should=[*places] or None),
            limit=count,
            with_payload=False,
        )
        return [UUID(str(point.id)) for point in found.points]


def get_vector_index() -> VectorIndex:
    return VectorIndex(get_qdrant(), get_settings().qdrant_collection)
