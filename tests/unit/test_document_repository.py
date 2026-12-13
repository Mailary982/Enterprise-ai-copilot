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