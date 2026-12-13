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
from app.retrieval.lexical_search import (
    LexicalSearch,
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
async def test_lexical_search_returns_matching_chunk(
    db_session: AsyncSession,
) -> None:

    document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="support_policy.pdf",
        version=1,
        storage_uri="test://tenant-a/support-policy.pdf",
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
            "Priority one incidents require an "
            "immediate response from the support team."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
    )

    db_session.add_all(
        [
            document,
            chunk,
        ]
    )

    await db_session.commit()

    search = LexicalSearch(
        db_session
    )

    results = await search.search(
        query="priority one incidents",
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
        == "support_policy.pdf"
    )

    assert results[0].score > 0


@pytest.mark.asyncio
async def test_lexical_search_returns_empty_for_blank_query(
    db_session: AsyncSession,
) -> None:

    search = LexicalSearch(
        db_session
    )

    results = await search.search(
        query="   ",
        tenant_id=TENANT_A,
        top_k=5,
    )

    assert results == []


@pytest.mark.asyncio
async def test_lexical_search_enforces_tenant_isolation(
    db_session: AsyncSession,
) -> None:

    tenant_a_document = Document(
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

    tenant_b_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_B,
        name="tenant_b_secret.pdf",
        version=1,
        storage_uri="test://tenant-b/secret.pdf",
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
        content=(
            "The company travel policy requires "
            "manager approval."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
    )

    tenant_b_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=tenant_b_document.id,
        tenant_id=TENANT_B,
        content=(
            "The company travel policy contains "
            "confidential information."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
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

    search = LexicalSearch(
        db_session
    )

    results = await search.search(
        query="travel policy",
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
async def test_lexical_search_ignores_non_indexed_documents(
    db_session: AsyncSession,
) -> None:

    indexed_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="indexed_policy.pdf",
        version=1,
        storage_uri="test://indexed-policy.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    processing_document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="processing_policy.pdf",
        version=1,
        storage_uri="test://processing-policy.pdf",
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
        content=(
            "The reimbursement policy applies "
            "to all employees."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
    )

    processing_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=processing_document.id,
        tenant_id=TENANT_A,
        content=(
            "The reimbursement policy applies "
            "to all employees."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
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

    search = LexicalSearch(
        db_session
    )

    results = await search.search(
        query="reimbursement policy",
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
async def test_lexical_search_orders_results_by_score(
    db_session: AsyncSession,
) -> None:

    document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="ranking_policy.pdf",
        version=1,
        storage_uri="test://ranking-policy.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    weak_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=document.id,
        tenant_id=TENANT_A,
        content=(
            "Travel is discussed in this policy."
        ),
        chunk_metadata={
            "page_number": 1,
        },
        chunk_index=0,
    )

    strong_chunk = DocumentChunk(
        id=uuid.uuid4(),
        document_id=document.id,
        tenant_id=TENANT_A,
        content=(
            "Travel policy defines the travel "
            "approval process. The travel policy "
            "also defines travel reimbursement."
        ),
        chunk_metadata={
            "page_number": 2,
        },
        chunk_index=1,
    )

    db_session.add_all(
        [
            document,
            weak_chunk,
            strong_chunk,
        ]
    )

    await db_session.commit()

    search = LexicalSearch(
        db_session
    )

    results = await search.search(
        query="travel policy",
        tenant_id=TENANT_A,
        top_k=10,
    )

    assert len(results) == 2

    assert (
        results[0].score
        >= results[1].score
    )

    assert (
        results[0].chunk.id
        == strong_chunk.id
    )


@pytest.mark.asyncio
async def test_lexical_search_respects_top_k(
    db_session: AsyncSession,
) -> None:

    document = Document(
        id=uuid.uuid4(),
        tenant_id=TENANT_A,
        name="top_k_policy.pdf",
        version=1,
        storage_uri="test://top-k-policy.pdf",
        status=DocumentStatus.INDEXED,
        checksum=uuid.uuid4().hex,
        content_type="application/pdf",
        file_size=100,
        created_by=USER_A,
    )

    chunks = []

    for index in range(5):

        chunk = DocumentChunk(
            id=uuid.uuid4(),
            document_id=document.id,
            tenant_id=TENANT_A,
            content=(
                f"Travel policy information "
                f"for employee category {index}."
            ),
            chunk_metadata={
                "page_number": index + 1,
            },
            chunk_index=index,
        )

        chunks.append(chunk)

    db_session.add(
        document
    )

    db_session.add_all(
        chunks
    )

    await db_session.commit()

    search = LexicalSearch(
        db_session
    )

    results = await search.search(
        query="travel policy",
        tenant_id=TENANT_A,
        top_k=2,
    )

    assert len(results) == 2