import uuid

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config.settings import get_settings
from app.models.document import (
    Document,
    DocumentStatus,
)
from app.models.document_chunk import (
    DocumentChunk,
)
from app.retrieval.vector_search import (
    VectorSearch,
)


TENANT_A = uuid.UUID(
    "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
)

TENANT_B = uuid.UUID(
    "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
)

USER_A = uuid.UUID(
    "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaa01"
)

USER_B = uuid.UUID(
    "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbb01"
)


def make_embedding(
    first_value: float,
) -> list[float]:

    embedding = [0.0] * 768

    embedding[0] = first_value

    return embedding


@pytest.fixture()
async def db_session() -> AsyncSession:

    settings = get_settings()

    engine = create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with session_factory() as session:

        try:

            yield session

        finally:

            await session.rollback()

            await session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.tenant_id.in_(
                        [
                            TENANT_A,
                            TENANT_B,
                        ]
                    )
                )
            )

            await session.execute(
                delete(Document).where(
                    Document.tenant_id.in_(
                        [
                            TENANT_A,
                            TENANT_B,
                        ]
                    )
                )
            )

            await session.commit()

    await engine.dispose()


@pytest.mark.asyncio
async def test_vector_search_returns_relevant_chunk(
    db_session: AsyncSession,
) -> None:

    document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="tenant_a_policy.pdf",
        version=1,
        storage_uri="test://tenant-a/policy.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=document.id,
        tenant_id=TENANT_A,
        content=(
            "Employees must obtain manager approval "
            "before international travel."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
        embedding=make_embedding(1.0),
    )

    db_session.add_all(
        [
            document,
            chunk,
        ]
    )

    await db_session.commit()

    search = VectorSearch(
        db_session
    )

    results = await search.search(
        query_embedding=make_embedding(1.0),
        tenant_id=TENANT_A,
        top_k=5,
    )

    assert results

    assert (
        results[0].chunk.id
        == chunk.id
    )

    assert (
        results[0].document_name
        == "tenant_a_policy.pdf"
    )

    assert results[0].distance == pytest.approx(
        0.0,
        abs=1e-6,
    )


@pytest.mark.asyncio
async def test_vector_search_enforces_tenant_isolation(
    db_session: AsyncSession,
) -> None:

    tenant_a_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="tenant_a.pdf",
        version=1,
        storage_uri="test://tenant-a/document.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    tenant_b_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_B,
        name="tenant_b_secret.pdf",
        version=1,
        storage_uri="test://tenant-b/document.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_B,
    )

    tenant_a_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=tenant_a_document.id,
        tenant_id=TENANT_A,
        content="Tenant A confidential policy.",
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
        embedding=make_embedding(1.0),
    )

    tenant_b_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=tenant_b_document.id,
        tenant_id=TENANT_B,
        content="Tenant B confidential secret.",
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
        embedding=make_embedding(1.0),
    )

    db_session.add_all(
        [
            tenant_a_document,
            tenant_b_document,
            tenant_a_chunk,
            tenant_b_chunk,
        ]
    )

    await db_session.commit()

    search = VectorSearch(
        db_session
    )

    results = await search.search(
        query_embedding=make_embedding(1.0),
        tenant_id=TENANT_A,
        top_k=10,
    )

    result_chunk_ids = {
        result.chunk.id
        for result in results
    }

    assert (
        tenant_a_chunk.id
        in result_chunk_ids
    )

    assert (
        tenant_b_chunk.id
        not in result_chunk_ids
    )


@pytest.mark.asyncio
async def test_vector_search_ignores_non_indexed_documents(
    db_session: AsyncSession,
) -> None:

    indexed_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="indexed.pdf",
        version=1,
        storage_uri="test://indexed.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    processing_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="processing.pdf",
        version=1,
        storage_uri="test://processing.pdf",
        status=DocumentStatus.PROCESSING,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    indexed_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=indexed_document.id,
        tenant_id=TENANT_A,
        content="Indexed document content.",
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
        embedding=make_embedding(1.0),
    )

    processing_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=processing_document.id,
        tenant_id=TENANT_A,
        content="Processing document content.",
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
        embedding=make_embedding(1.0),
    )

    db_session.add_all(
        [
            indexed_document,
            processing_document,
            indexed_chunk,
            processing_chunk,
        ]
    )

    await db_session.commit()

    search = VectorSearch(
        db_session
    )

    results = await search.search(
        query_embedding=make_embedding(1.0),
        tenant_id=TENANT_A,
        top_k=10,
    )

    result_chunk_ids = {
        result.chunk.id
        for result in results
    }

    assert (
        indexed_chunk.id
        in result_chunk_ids
    )

    assert (
        processing_chunk.id
        not in result_chunk_ids
    )


@pytest.mark.asyncio
async def test_vector_search_respects_distance_threshold(
    db_session: AsyncSession,
) -> None:

    document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="threshold.pdf",
        version=1,
        storage_uri="test://threshold.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    relevant_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=document.id,
        tenant_id=TENANT_A,
        content="Relevant content.",
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
        embedding=make_embedding(1.0),
    )

    distant_embedding = [0.0] * 768
    distant_embedding[1] = 1.0

    distant_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=document.id,
        tenant_id=TENANT_A,
        content="Distant content.",
        chunk_metadata={
            "page_number": 2,
        },
        chunk_index=1,
        embedding=distant_embedding,
    )

    db_session.add_all(
        [
            document,
            relevant_chunk,
            distant_chunk,
        ]
    )

    await db_session.commit()

    search = VectorSearch(
        db_session
    )

    results = await search.search(
        query_embedding=make_embedding(1.0),
        tenant_id=TENANT_A,
        top_k=10,
    )

    result_chunk_ids = {
        result.chunk.id
        for result in results
    }

    assert (
        relevant_chunk.id
        in result_chunk_ids
    )

    assert (
        distant_chunk.id
        not in result_chunk_ids
    )


@pytest.mark.asyncio
async def test_vector_search_respects_top_k(
    db_session: AsyncSession,
) -> None:

    document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="top-k.pdf",
        version=1,
        storage_uri="test://top-k.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    chunks = []

    for index in range(5):

        embedding = make_embedding(1.0)

        chunk = DocumentChunk(
            id=uuid.uuid4(),
            document_id=document.id,
            tenant_id=TENANT_A,
            content=f"Chunk {index}",
            chunk_metadata={
                "page_number": 1,
            },
            chunk_index=index,
            embedding=embedding,
        )

        chunks.append(chunk)

    db_session.add(
        document
    )

    db_session.add_all(
        chunks
    )

    await db_session.commit()

    search = VectorSearch(
        db_session
    )

    results = await search.search(
        query_embedding=make_embedding(1.0),
        tenant_id=TENANT_A,
        top_k=2,
    )

    assert len(results) == 2