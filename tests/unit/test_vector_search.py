import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.retrieval.vector_search import (
    VectorSearch,
    VectorSearchResult,
)


TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)


def make_vector_search() -> VectorSearch:
    search = object.__new__(
        VectorSearch
    )

    search.session = MagicMock()

    search.max_cosine_distance = 0.5

    return search


def test_vector_search_result() -> None:

    chunk = MagicMock()

    result = VectorSearchResult(
        chunk=chunk,
        document_name="policy.pdf",
        distance=0.12,
    )

    assert result.chunk is chunk

    assert (
        result.document_name
        == "policy.pdf"
    )

    assert result.distance == 0.12


@pytest.mark.asyncio
async def test_vector_search_returns_results() -> None:

    search = make_vector_search()

    chunk = MagicMock()

    database_result = MagicMock()

    database_result.all.return_value = [
        (
            chunk,
            "policy.pdf",
            0.12,
        )
    ]

    search.session.execute = AsyncMock(
        return_value=database_result
    )

    results = await search.search(
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_ID,
        top_k=5,
    )

    assert len(results) == 1

    assert results[0].chunk is chunk

    assert (
        results[0].document_name
        == "policy.pdf"
    )

    assert (
        results[0].distance
        == 0.12
    )

    search.session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_vector_search_returns_empty_list() -> None:

    search = make_vector_search()

    database_result = MagicMock()

    database_result.all.return_value = []

    search.session.execute = AsyncMock(
        return_value=database_result
    )

    results = await search.search(
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_ID,
        top_k=5,
    )

    assert results == []

    search.session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_vector_search_converts_distance_to_float() -> None:

    search = make_vector_search()

    chunk = MagicMock()

    database_result = MagicMock()

    database_result.all.return_value = [
        (
            chunk,
            "security.pdf",
            0.2345,
        )
    ]

    search.session.execute = AsyncMock(
        return_value=database_result
    )

    results = await search.search(
        query_embedding=[0.2] * 768,
        tenant_id=TENANT_ID,
        top_k=10,
    )

    assert isinstance(
        results[0].distance,
        float,
    )

    assert (
        results[0].distance
        == 0.2345
    )