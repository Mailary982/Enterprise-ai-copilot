import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.ingestion.parsers.base import ParsedPage
from app.models.document import DocumentStatus
from app.services.ingestion_service import IngestionService


TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

DOCUMENT_ID = uuid.UUID(
    "10000000-0000-0000-0000-000000000001"
)


def make_document(
    *,
    content_type: str = "text/plain",
    status: DocumentStatus = DocumentStatus.UPLOADED,
):
    document = MagicMock()

    document.id = DOCUMENT_ID
    document.tenant_id = TENANT_ID
    document.name = "test.txt"
    document.version = 1
    document.storage_uri = (
        "data/uploads/test-document.txt"
    )
    document.content_type = content_type
    document.status = status

    return document


def make_service():

    session = MagicMock()

    storage = MagicMock()

    service = IngestionService(
        session=session,
        storage=storage,
    )

    return service, session, storage


@pytest.mark.asyncio
async def test_process_document_not_found():

    service, _, _ = make_service()

    service.repository.get_by_id = AsyncMock(
        return_value=None
    )

    with pytest.raises(
        ValueError,
        match="Document not found.",
    ):

        await service.process(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )


@pytest.mark.asyncio
async def test_process_archived_document_rejected():

    service, _, _ = make_service()

    document = make_document(
        status=DocumentStatus.ARCHIVED
    )

    service.repository.get_by_id = AsyncMock(
        return_value=document
    )

    service.repository.update_status = AsyncMock()

    with pytest.raises(
        ValueError,
        match="Archived documents cannot be processed.",
    ):

        await service.process(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

    service.repository.update_status.assert_not_called()


@pytest.mark.asyncio
async def test_get_parser_returns_text_parser():

    service, _, _ = make_service()

    parser = service._get_parser(
        "text/plain"
    )

    from app.ingestion.parsers.text import TextParser

    assert isinstance(
        parser,
        TextParser,
    )


@pytest.mark.asyncio
async def test_get_parser_returns_pdf_parser():

    service, _, _ = make_service()

    parser = service._get_parser(
        "application/pdf"
    )

    from app.ingestion.parsers.pdf import PDFParser

    assert isinstance(
        parser,
        PDFParser,
    )


@pytest.mark.asyncio
async def test_get_parser_rejects_unsupported_content_type():

    service, _, _ = make_service()

    with pytest.raises(
        ValueError,
        match="Unsupported content type",
    ):

        service._get_parser(
            "application/json"
        )


@pytest.mark.asyncio
async def test_build_chunks_creates_embedded_document_chunks():

    service, _, _ = make_service()

    document = make_document()

    parser = MagicMock()

    parser.parse = AsyncMock(
        return_value=[
            ParsedPage(
                page_number=1,
                text=(
                    "  Hello   world.\n\n"
                    "This is a test document.  "
                ),
            )
        ]
    )

    embedding = [0.1] * (
        service.embedding_provider.dimension
    )

    service.embedding_provider.embed = AsyncMock(
        return_value=embedding
    )

    with patch.object(
        service,
        "_get_parser",
        return_value=parser,
    ):

        chunks = await service._build_chunks(
            document=document,
            data=b"hello world",
        )

    parser.parse.assert_awaited_once_with(
        b"hello world"
    )

    service.embedding_provider.embed.assert_awaited()

    assert len(chunks) == 1

    chunk = chunks[0]

    assert chunk.document_id == DOCUMENT_ID
    assert chunk.tenant_id == TENANT_ID
    assert chunk.chunk_index == 0
    assert chunk.embedding == embedding

    # The normalizer preserves paragraph separation.
    assert "Hello world." in chunk.content
    assert (
        "This is a test document."
        in chunk.content
    )

    assert (
        chunk.chunk_metadata["document_name"]
        == "test.txt"
    )

    assert (
        chunk.chunk_metadata["page_number"]
        == 1
    )

    assert (
        chunk.chunk_metadata["document_version"]
        == 1
    )

    assert (
        chunk.chunk_metadata["source"]
        == "test.txt"
    )


@pytest.mark.asyncio
async def test_build_chunks_skips_empty_pages():

    service, _, _ = make_service()

    document = make_document()

    parser = MagicMock()

    parser.parse = AsyncMock(
        return_value=[
            ParsedPage(
                page_number=1,
                text="   \n\n",
            ),
            ParsedPage(
                page_number=2,
                text="Useful content",
            ),
        ]
    )

    embedding = [0.1] * (
        service.embedding_provider.dimension
    )

    service.embedding_provider.embed = AsyncMock(
        return_value=embedding
    )

    with patch.object(
        service,
        "_get_parser",
        return_value=parser,
    ):

        chunks = await service._build_chunks(
            document=document,
            data=b"test",
        )

    assert len(chunks) == 1

    assert (
        chunks[0].content
        == "Useful content"
    )

    assert (
        chunks[0].chunk_metadata["page_number"]
        == 2
    )


@pytest.mark.asyncio
async def test_build_chunks_rejects_document_without_extractable_text():

    service, _, _ = make_service()

    document = make_document()

    parser = MagicMock()

    parser.parse = AsyncMock(
        return_value=[
            ParsedPage(
                page_number=1,
                text="   ",
            ),
            ParsedPage(
                page_number=2,
                text="\n\n",
            ),
        ]
    )

    with patch.object(
        service,
        "_get_parser",
        return_value=parser,
    ):

        with pytest.raises(
            ValueError,
            match="Document contains no extractable text.",
        ):

            await service._build_chunks(
                document=document,
                data=b"empty",
            )


@pytest.mark.asyncio
async def test_build_chunks_rejects_embedding_dimension_mismatch():

    service, _, _ = make_service()

    document = make_document()

    parser = MagicMock()

    parser.parse = AsyncMock(
        return_value=[
            ParsedPage(
                page_number=1,
                text="Some content",
            )
        ]
    )

    wrong_dimension_embedding = [0.1] * 10

    service.embedding_provider.embed = AsyncMock(
        return_value=wrong_dimension_embedding
    )

    with patch.object(
        service,
        "_get_parser",
        return_value=parser,
    ):

        with pytest.raises(
            ValueError,
            match="Embedding dimension mismatch",
        ):

            await service._build_chunks(
                document=document,
                data=b"test",
            )


@pytest.mark.asyncio
async def test_process_success_marks_document_indexed():

    service, _, storage = make_service()

    document = make_document()

    service.repository.get_by_id = AsyncMock(
        return_value=document
    )

    storage.read = AsyncMock(
        return_value=b"Hello world"
    )

    chunks = [
        MagicMock()
    ]

    service._build_chunks = AsyncMock(
        return_value=chunks
    )

    service.repository.update_status = AsyncMock()

    service.repository.replace_chunks = AsyncMock()

    await service.process(
        document_id=DOCUMENT_ID,
        tenant_id=TENANT_ID,
    )

    storage.read.assert_awaited_once_with(
        document.storage_uri
    )

    service.repository.update_status.assert_awaited_once_with(
        document=document,
        status=DocumentStatus.PROCESSING,
        error_message=None,
    )

    service._build_chunks.assert_awaited_once_with(
        document=document,
        data=b"Hello world",
    )

    service.repository.replace_chunks.assert_awaited_once_with(
        document=document,
        chunks=chunks,
    )


@pytest.mark.asyncio
async def test_process_failure_marks_document_failed():

    service, _, storage = make_service()

    document = make_document()

    service.repository.get_by_id = AsyncMock(
        return_value=document
    )

    storage.read = AsyncMock(
        side_effect=RuntimeError(
            "Storage unavailable"
        )
    )

    service.repository.update_status = AsyncMock()

    with pytest.raises(
        RuntimeError,
        match="Storage unavailable",
    ):

        await service.process(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

    assert (
        service.repository.update_status.await_count
        == 2
    )

    calls = (
        service.repository.update_status.await_args_list
    )

    assert (
        calls[0].kwargs["status"]
        == DocumentStatus.PROCESSING
    )

    assert (
        calls[1].kwargs["status"]
        == DocumentStatus.FAILED
    )

    assert (
        calls[1].kwargs["error_message"]
        == "Storage unavailable"
    )


@pytest.mark.asyncio
async def test_retry_rejects_missing_document():

    service, _, _ = make_service()

    service.repository.get_by_id = AsyncMock(
        return_value=None
    )

    with pytest.raises(
        ValueError,
        match="Document not found.",
    ):

        await service.retry(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )


@pytest.mark.asyncio
async def test_retry_rejects_non_failed_document():

    service, _, _ = make_service()

    document = make_document(
        status=DocumentStatus.INDEXED
    )

    service.repository.get_by_id = AsyncMock(
        return_value=document
    )

    with pytest.raises(
        ValueError,
        match="Only failed documents can be retried.",
    ):

        await service.retry(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )


@pytest.mark.asyncio
async def test_retry_processes_failed_document():

    service, _, _ = make_service()

    document = make_document(
        status=DocumentStatus.FAILED
    )

    service.repository.get_by_id = AsyncMock(
        return_value=document
    )

    service.process = AsyncMock()

    await service.retry(
        document_id=DOCUMENT_ID,
        tenant_id=TENANT_ID,
    )

    service.process.assert_awaited_once_with(
        document_id=DOCUMENT_ID,
        tenant_id=TENANT_ID,
    )