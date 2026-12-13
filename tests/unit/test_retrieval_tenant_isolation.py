import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.retrieval.lexical_search import LexicalSearch
from app.retrieval.vector_search import VectorSearch


TENANT_A = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

TENANT_B = uuid.UUID(
    "00000000-0000-0000-0000-000000000002"
)


@pytest.mark.asyncio
async def test_vector_search_uses_requested_tenant() -> None:

    session = MagicMock()

    database_result = MagicMock()

    database_result.all.return_value = []

    session.execute = AsyncMock(
        return_value=database_result
    )

    search = object.__new__(
        VectorSearch
    )

    search.session = session
    search.max_cosine_distance = 0.5

    await search.search(
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_A,
        top_k=5,
    )

    session.execute.assert_awaited_once()

    statement = (
        session.execute.await_args.args[0]
    )

    compiled = statement.compile(
        compile_kwargs={
            "literal_binds": False
        }
    )

    sql = str(
        compiled
    )

    assert "document_chunks.tenant_id" in sql

    assert "documents.tenant_id" in sql


@pytest.mark.asyncio
async def test_lexical_search_uses_requested_tenant() -> None:

    session = MagicMock()

    database_result = MagicMock()

    database_result.all.return_value = []

    session.execute = AsyncMock(
        return_value=database_result
    )

    search = LexicalSearch(
        session=session
    )

    await search.search(
        query="travel policy",
        tenant_id=TENANT_A,
        top_k=5,
    )

    session.execute.assert_awaited_once()

    statement = (
        session.execute.await_args.args[0]
    )

    compiled = statement.compile(
        compile_kwargs={
            "literal_binds": False
        }
    )

    sql = str(
        compiled
    )

    assert "document_chunks.tenant_id" in sql

    assert "documents.tenant_id" in sql


@pytest.mark.asyncio
async def test_vector_search_does_not_query_empty_tenant_results() -> None:

    session = MagicMock()

    database_result = MagicMock()

    database_result.all.return_value = []

    session.execute = AsyncMock(
        return_value=database_result
    )

    search = object.__new__(
        VectorSearch
    )

    search.session = session
    search.max_cosine_distance = 0.5

    results = await search.search(
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_B,
        top_k=5,
    )

    assert results == []

    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_lexical_search_does_not_query_empty_tenant_results() -> None:

    session = MagicMock()

    database_result = MagicMock()

    database_result.all.return_value = []

    session.execute = AsyncMock(
        return_value=database_result
    )

    search = LexicalSearch(
        session=session
    )

    results = await search.search(
        query="security policy",
        tenant_id=TENANT_B,
        top_k=5,
    )

    assert results == []

    session.execute.assert_awaited_once()