from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.ai.embeddings.gemini import (
    GeminiEmbeddingProvider,
)


def test_embedding_rejects_empty_text():

    provider = object.__new__(
        GeminiEmbeddingProvider
    )

    provider.dimension = 768

    with pytest.raises(
        ValueError,
        match="empty text",
    ):

        import asyncio

        asyncio.run(
            provider.embed("")
        )


@pytest.mark.asyncio
async def test_embedding_validates_dimension():

    provider = object.__new__(
        GeminiEmbeddingProvider
    )

    provider.dimension = 768
    provider.model = "test-model"

    embedding_values = [
        0.1
    ] * 10

    embedding = MagicMock()

    embedding.values = (
        embedding_values
    )

    result = MagicMock()

    result.embeddings = [
        embedding
    ]

    provider.client = MagicMock()

    provider.client.aio.models.embed_content = (
        AsyncMock(
            return_value=result
        )
    )

    with pytest.raises(
        RuntimeError,
        match="expected 768",
    ):

        await provider.embed(
            "test text"
        )


@pytest.mark.asyncio
async def test_embedding_accepts_correct_dimension():

    provider = object.__new__(
        GeminiEmbeddingProvider
    )

    provider.dimension = 768
    provider.model = "test-model"

    embedding_values = [
        0.1
    ] * 768

    embedding = MagicMock()

    embedding.values = (
        embedding_values
    )

    result = MagicMock()

    result.embeddings = [
        embedding
    ]

    provider.client = MagicMock()

    provider.client.aio.models.embed_content = (
        AsyncMock(
            return_value=result
        )
    )

    returned = await provider.embed(
        "test text"
    )

    assert len(returned) == 768

    provider.client.aio.models.embed_content.assert_awaited_once()