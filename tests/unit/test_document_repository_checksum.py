from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.document import (
    Document,
    DocumentStatus,
)
from app.repositories.document_repository import (
    DocumentRepository,
)


@pytest.mark.asyncio
async def test_replace_chunks_commits_atomically():

    session = MagicMock()

    session.execute = AsyncMock()

    session.commit = AsyncMock()

    session.refresh = AsyncMock()

    session.rollback = AsyncMock()

    repository = DocumentRepository(
        session
    )

    document = MagicMock(
        spec=Document
    )

    document.id = (
        "11111111-1111-1111-1111-111111111111"
    )

    document.tenant_id = (
        "00000000-0000-0000-0000-000000000001"
    )

    chunks = [
        MagicMock()
    ]

    await repository.replace_chunks(
        document=document,
        chunks=chunks,
    )

    session.execute.assert_awaited_once()

    session.add_all.assert_called_once_with(
        chunks
    )

    assert (
        document.status
        == DocumentStatus.INDEXED
    )

    assert (
        document.error_message
        is None
    )

    session.commit.assert_awaited_once()

    session.refresh.assert_awaited_once_with(
        document
    )

    session.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_replace_chunks_rolls_back_on_failure():

    session = MagicMock()

    session.execute = AsyncMock(
        side_effect=RuntimeError(
            "database failure"
        )
    )

    session.rollback = AsyncMock()

    session.commit = AsyncMock()

    repository = DocumentRepository(
        session
    )

    document = MagicMock(
        spec=Document
    )

    document.id = (
        "11111111-1111-1111-1111-111111111111"
    )

    document.tenant_id = (
        "00000000-0000-0000-0000-000000000001"
    )

    with pytest.raises(
        RuntimeError,
        match="database failure",
    ):

        await repository.replace_chunks(
            document=document,
            chunks=[],
        )

    session.rollback.assert_awaited_once()

    session.commit.assert_not_awaited()

@pytest.mark.asyncio
async def test_delete_document_deletes_chunks_and_document():
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    repository = DocumentRepository(session)

    document = MagicMock(spec=Document)

    first_result = MagicMock()
    first_result.scalar_one_or_none.return_value = document

    session.execute.side_effect = [
        first_result,
        MagicMock(),
        MagicMock(),
    ]

    document_id = "11111111-1111-1111-1111-111111111111"
    tenant_id = "00000000-0000-0000-0000-000000000001"

    deleted = await repository.delete_document(
        document_id=document_id,
        tenant_id=tenant_id,
    )

    assert deleted is document
    assert session.execute.await_count == 3
    session.commit.assert_awaited_once()
    session.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_document_returns_none_when_not_found():
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    repository = DocumentRepository(session)

    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result

    deleted = await repository.delete_document(
        document_id="11111111-1111-1111-1111-111111111111",
        tenant_id="00000000-0000-0000-0000-000000000001",
    )

    assert deleted is None
    session.execute.assert_awaited_once()
    session.commit.assert_not_awaited()
    session.rollback.assert_not_awaited()
