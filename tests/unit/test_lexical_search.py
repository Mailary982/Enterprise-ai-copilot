import uuid
from types import SimpleNamespace

import pytest

from app.retrieval.lexical_search import (
    LexicalSearch,
    LexicalSearchResult,
)


def test_lexical_search_result() -> None:

    chunk = SimpleNamespace(
        id=uuid.uuid4()
    )

    result = LexicalSearchResult(
        chunk=chunk,
        document_name="policy.pdf",
        score=0.85,
    )

    assert result.chunk == chunk

    assert (
        result.document_name
        == "policy.pdf"
    )

    assert result.score == 0.85


@pytest.mark.asyncio
async def test_empty_query_returns_empty_list() -> None:

    class FakeSession:
        async def execute(self, statement):
            raise AssertionError(
                "Database should not be queried "
                "for an empty query."
            )

    search = LexicalSearch(
        session=FakeSession()
    )

    results = await search.search(
        query="   ",
        tenant_id=uuid.uuid4(),
        top_k=5,
    )

    assert results == []