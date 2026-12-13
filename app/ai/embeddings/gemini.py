from __future__ import annotations

import hashlib
import time
from collections import OrderedDict

from google import genai
from google.genai import types

from app.ai.embeddings.base import EmbeddingProvider
from app.config.settings import get_settings


# ---------------------------------------------------------------------------
# Shared query-embedding cache
# ---------------------------------------------------------------------------
#
# The embedding provider may be instantiated more than once during the
# lifetime of the application. Therefore the cache must live outside the
# provider instance.
#
# This cache is process-local:
# - Maximum 256 queries
# - Entries expire after 5 minutes
# - LRU eviction prevents unbounded memory growth
#
# Document embeddings are NOT cached here because they are already persisted
# in PostgreSQL/pgvector during document ingestion.
# ---------------------------------------------------------------------------

_CACHE_TTL_SECONDS = 300
_CACHE_MAX_SIZE = 256

_embedding_cache: OrderedDict[
    str,
    tuple[float, list[float]],
] = OrderedDict()


def _normalize_text(
    text: str,
) -> str:
    """
    Normalize whitespace so semantically identical queries such as:

        "What is the P1 support response target?"

    and:

        "  What is the P1 support response target?  "

    use the same cache entry.
    """

    return " ".join(
        text.strip().split()
    )


def _build_cache_key(
    model: str,
    dimension: int,
    text: str,
) -> str:
    """
    Build a collision-resistant cache key.

    The model and dimensionality are included so cached vectors are never
    accidentally reused after an embedding configuration change.
    """

    normalized_text = _normalize_text(
        text
    )

    raw_key = (
        f"{model}:"
        f"{dimension}:"
        f"{normalized_text}"
    )

    return hashlib.sha256(
        raw_key.encode("utf-8")
    ).hexdigest()


def _get_cached_embedding(
    key: str,
) -> list[float] | None:
    """
    Return a valid cached embedding or None on cache miss/expiry.
    """

    cached = _embedding_cache.get(key)

    if cached is None:
        return None

    created_at, embedding = cached

    if (
        time.monotonic() - created_at
        > _CACHE_TTL_SECONDS
    ):
        _embedding_cache.pop(
            key,
            None,
        )
        return None

    # LRU: mark this entry as recently used.
    _embedding_cache.move_to_end(
        key
    )

    return list(embedding)


def _cache_embedding(
    key: str,
    embedding: list[float],
) -> None:
    """
    Store an embedding and enforce the cache size limit.
    """

    _embedding_cache[key] = (
        time.monotonic(),
        list(embedding),
    )

    _embedding_cache.move_to_end(
        key
    )

    while (
        len(_embedding_cache)
        > _CACHE_MAX_SIZE
    ):
        _embedding_cache.popitem(
            last=False
        )


class GeminiEmbeddingProvider(
    EmbeddingProvider
):

    def __init__(self) -> None:

        settings = get_settings()

        if not settings.gemini_api_key:
            raise RuntimeError(
                "Gemini API key is not configured."
            )

        self.client = genai.Client(
            api_key=settings.gemini_api_key,
        )

        self.model = (
            settings.gemini_embedding_model
        )

        self.dimension = (
            settings.gemini_embedding_dimension
        )

    async def embed(
        self,
        text: str,
    ) -> list[float]:

        if not text or not text.strip():
            raise ValueError(
                "Cannot generate an embedding "
                "for empty text."
            )

        normalized_text = _normalize_text(
            text
        )

        cache_key = _build_cache_key(
            model=self.model,
            dimension=self.dimension,
            text=normalized_text,
        )

        cached_embedding = (
            _get_cached_embedding(
                cache_key
            )
        )

        if cached_embedding is not None:
            return cached_embedding

        result = (
            await self.client.aio.models.embed_content(
                model=self.model,
                contents=normalized_text,
                config=types.EmbedContentConfig(
                    output_dimensionality=(
                        self.dimension
                    ),
                ),
            )
        )

        if not result.embeddings:
            raise RuntimeError(
                "Gemini returned no embedding."
            )

        embedding = list(
            result.embeddings[0].values
        )

        if len(embedding) != self.dimension:
            raise RuntimeError(
                "Gemini returned an embedding "
                f"with {len(embedding)} dimensions; "
                f"expected {self.dimension}."
            )

        _cache_embedding(
            cache_key,
            embedding,
        )

        return embedding