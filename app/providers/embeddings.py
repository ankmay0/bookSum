"""Turns text into meaning (384 numbers) on this computer."""

from functools import lru_cache

from fastembed import TextEmbedding

from app.core.config import get_settings

# shortcut: this small model reads about the first 200 words of a text and is best in English,
# swap in a multilingual model when other languages matter.
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache
def _model() -> TextEmbedding:
    return TextEmbedding(MODEL, cache_dir=get_settings().embedding_cache, threads=2)


def embed(texts: list[str]) -> list[list[float]]:
    return [vector.tolist() for vector in _model().embed(texts, batch_size=32)]
