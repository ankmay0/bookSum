"""Qdrant holds only the meaning (vectors) of texts. The texts themselves stay in PostgreSQL, under the same UUID."""

from functools import lru_cache

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

from app.core.config import get_settings

VECTOR_SIZE = 384  # all-MiniLM-L6-v2


@lru_cache
def get_qdrant() -> QdrantClient:
    """The client, with the collection and its filter indexes in place."""
    settings = get_settings()
    client = QdrantClient(url=settings.qdrant_url, timeout=30)
    if not client.collection_exists(settings.qdrant_collection):
        client.create_collection(settings.qdrant_collection, VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE))
        for field in ("owner_id", "book_id", "kind", "chapter"):
            client.create_payload_index(settings.qdrant_collection, field, PayloadSchemaType.KEYWORD)
    return client
