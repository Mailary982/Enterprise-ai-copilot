import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.rag.query_decomposer import (
    DecomposedQuery,
)
from app.rag.schemas import (
    RetrievedEvidence,
)
from app.rag.service import (
    INSUFFICIENT_EVIDENCE_RESPONSE,
    RAGService,
)


TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)


def make_service() -> RAGService:

    service = object.__new__(
        RAGService
    )

    service.embedding_provider = MagicMock()
    service.llm = MagicMock()
    service.query_decomposer = MagicMock()
    service.hybrid_search = MagicMock()
    service.reranker = MagicMock()

    service.max_context_chunks = 5
    service.rerank_top_k = 3

    return service


def make_chunk(
    content: str,
    chunk_index: int = 0,
    page_number: int | None = 1,
):

    chunk = MagicMock()

    chunk.id = uuid.uuid4()
    chunk.document_id = uuid.uuid4()
    chunk.chunk_index = chunk_index
    chunk.content = content

    if page_number is None:
        chunk.chunk_metadata = {}
    else:
        chunk.chunk_metadata = {
            "page_number": page_number
        }

    return chunk


def make_hybrid_result(
    content: str,
    document_name: str = "test.pdf",
    chunk_index: int = 0,
    page_number: int | None = 1,
    rrf_score: float = 0.5,
    vector_score: float | None = 0.1,
    lexical_score: float | None = 0.8,
):

    result = MagicMock()

    result.chunk = make_chunk(
        content=content,
        chunk_index=chunk_index,
        page_number=page_number,
    )

    result.document_name = document_name
    result.rrf_score = rrf_score
    result.vector_score = vector_score
    result.lexical_score = lexical_score

    return result


def make_reranked_evidence(
    content: str,
    document_name: str = "test.pdf",
    chunk_index: int = 0,
    page_number: int | None = 1,
    rrf_score: float = 0.5,
    rerank_score: float = 0.9,
) -> RetrievedEvidence:

    return RetrievedEvidence(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name=document_name,
        page_number=page_number,
        chunk_index=chunk_index,
        content=content,
        vector_distance=0.1,
        lexical_score=0.8,
        rrf_score=rrf_score,
        rerank_score=rerank_score,
    )


def configure_basic_pipeline(
    service: RAGService,
) -> None:

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[
                DecomposedQuery(
                    query="test question"
                )
            ]
        )
    )

    service.embedding_provider.embed = (
        AsyncMock(
            return_value=[
                0.1,
                0.2,
            ]
        )
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[
                make_hybrid_result(
                    content="Important evidence.",
                    document_name="policy.pdf",
                    chunk_index=0,
                    page_number=3,
                    rrf_score=0.8,
                )
            ]
        )
    )

    service.reranker.rerank = (
        AsyncMock(
            side_effect=lambda **kwargs: kwargs[
                "evidence"
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The policy states the required rule "
                "[Evidence 1]."
            )
        )
    )


@pytest.mark.asyncio
async def test_empty_question_returns_insufficient_evidence():

    service = make_service()

    answer, citations = await service.answer(
        question="   ",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []

    service.query_decomposer.decompose.assert_not_called()


@pytest.mark.asyncio
async def test_decomposer_empty_result_returns_insufficient_evidence():

    service = make_service()

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[]
        )
    )

    answer, citations = await service.answer(
        question="What is the policy?",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []

    service.query_decomposer.decompose.assert_awaited_once_with(
        "What is the policy?"
    )


@pytest.mark.asyncio
async def test_no_retrieval_results_returns_insufficient_evidence():

    service = make_service()

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[
                DecomposedQuery(
                    query="What is the policy?"
                )
            ]
        )
    )

    service.embedding_provider.embed = (
        AsyncMock(
            return_value=[0.1, 0.2]
        )
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[]
        )
    )

    answer, citations = await service.answer(
        question="What is the policy?",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []

    service.embedding_provider.embed.assert_awaited_once_with(
        "What is the policy?"
    )

    service.hybrid_search.search.assert_awaited_once()


@pytest.mark.asyncio
async def test_service_uses_authenticated_tenant_for_retrieval():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    call = (
        service.hybrid_search.search.await_args
    )

    assert (
        call.kwargs["tenant_id"]
        == TENANT_ID
    )


@pytest.mark.asyncio
async def test_service_embeds_each_decomposed_query():

    service = make_service()

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[
                DecomposedQuery(
                    query="first query"
                ),
                DecomposedQuery(
                    query="second query"
                ),
            ]
        )
    )

    service.embedding_provider.embed = (
        AsyncMock(
            side_effect=[
                [0.1, 0.2],
                [0.3, 0.4],
            ]
        )
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[]
        )
    )

    answer, citations = await service.answer(
        question="combined question",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []

    assert (
        service.embedding_provider.embed.await_count
        == 2
    )

    calls = (
        service.embedding_provider.embed.await_args_list
    )

    assert (
        calls[0].args[0]
        == "first query"
    )

    assert (
        calls[1].args[0]
        == "second query"
    )


@pytest.mark.asyncio
async def test_service_runs_hybrid_search_for_each_decomposed_query():

    service = make_service()

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[
                DecomposedQuery(
                    query="first query"
                ),
                DecomposedQuery(
                    query="second query"
                ),
            ]
        )
    )

    service.embedding_provider.embed = (
        AsyncMock(
            side_effect=[
                [0.1, 0.2],
                [0.3, 0.4],
            ]
        )
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[]
        )
    )

    await service.answer(
        question="combined question",
        tenant_id=TENANT_ID,
    )

    assert (
        service.hybrid_search.search.await_count
        == 2
    )

    calls = (
        service.hybrid_search.search.await_args_list
    )

    assert (
        calls[0].kwargs["query"]
        == "first query"
    )

    assert (
        calls[1].kwargs["query"]
        == "second query"
    )

    assert (
        calls[0].kwargs["tenant_id"]
        == TENANT_ID
    )

    assert (
        calls[1].kwargs["tenant_id"]
        == TENANT_ID
    )


@pytest.mark.asyncio
async def test_duplicate_content_is_removed():

    service = make_service()

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[
                DecomposedQuery(
                    query="query one"
                ),
                DecomposedQuery(
                    query="query two"
                ),
            ]
        )
    )

    service.embedding_provider.embed = (
        AsyncMock(
            return_value=[0.1, 0.2]
        )
    )

    duplicate_one = make_hybrid_result(
        content="Same important content.",
        document_name="Policy.pdf",
        rrf_score=0.9,
    )

    duplicate_two = make_hybrid_result(
        content="  Same   important   content.  ",
        document_name="policy.pdf",
        rrf_score=0.8,
    )

    service.hybrid_search.search = (
        AsyncMock(
            side_effect=[
                [duplicate_one],
                [duplicate_two],
            ]
        )
    )

    service.reranker.rerank = (
        AsyncMock(
            side_effect=lambda **kwargs: kwargs[
                "evidence"
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The policy says this. [Evidence 1]"
            )
        )
    )

    with patch(
        "app.rag.service.ContextBuilder.build",
        return_value="context",
    ):

        with patch(
            "app.rag.service.build_rag_prompt",
            return_value="prompt",
        ):

            await service.answer(
                question="combined question",
                tenant_id=TENANT_ID,
            )

    rerank_call = (
        service.reranker.rerank.await_args
    )

    evidence = (
        rerank_call.kwargs["evidence"]
    )

    assert len(evidence) == 1

    assert (
        evidence[0].content
        == "Same important content."
    )


@pytest.mark.asyncio
async def test_different_documents_with_same_content_are_deduplicated():

    service = make_service()

    service.query_decomposer.decompose = (
        AsyncMock(
            return_value=[
                DecomposedQuery(
                    query="test query"
                )
            ]
        )
    )

    service.embedding_provider.embed = (
        AsyncMock(
            return_value=[0.1, 0.2]
        )
    )

    first = make_hybrid_result(
        content="Same content",
        document_name="first.pdf",
        rrf_score=0.9,
    )

    second = make_hybrid_result(
        content="Same content",
        document_name="second.pdf",
        rrf_score=0.8,
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[
                first,
                second,
            ]
        )
    )

    service.reranker.rerank = (
        AsyncMock(
            side_effect=lambda **kwargs: kwargs[
                "evidence"
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "Both documents contain this. "
                "[Evidence 1] [Evidence 2]"
            )
        )
    )

    with patch(
        "app.rag.service.ContextBuilder.build",
        return_value="context",
    ):

        with patch(
            "app.rag.service.build_rag_prompt",
            return_value="prompt",
    ):

            await service.answer(
                question="test query",
                tenant_id=TENANT_ID,
            )

    rerank_call = (
        service.reranker.rerank.await_args
    )

    evidence = (
        rerank_call.kwargs["evidence"]
    )

    assert len(evidence) == 2


@pytest.mark.asyncio
async def test_max_context_chunks_is_respected():

    service = make_service()

    service.max_context_chunks = 2

    configure_basic_pipeline(
        service
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[
                make_hybrid_result(
                    content="First",
                    chunk_index=0,
                    rrf_score=0.9,
                ),
                make_hybrid_result(
                    content="Second",
                    chunk_index=1,
                    rrf_score=0.8,
                ),
                make_hybrid_result(
                    content="Third",
                    chunk_index=2,
                    rrf_score=0.7,
                ),
            ]
        )
    )

    await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    rerank_call = (
        service.reranker.rerank.await_args
    )

    evidence = (
        rerank_call.kwargs["evidence"]
    )

    assert len(evidence) == 2


@pytest.mark.asyncio
async def test_reranker_receives_original_question():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    await service.answer(
        question="Original user question",
        tenant_id=TENANT_ID,
    )

    service.reranker.rerank.assert_awaited_once()

    call = (
        service.reranker.rerank.await_args
    )

    assert (
        call.kwargs["query"]
        == "Original user question"
    )


@pytest.mark.asyncio
async def test_reranker_top_k_is_respected():

    service = make_service()

    service.rerank_top_k = 4

    configure_basic_pipeline(
        service
    )

    await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    call = (
        service.reranker.rerank.await_args
    )

    assert (
        call.kwargs["top_k"]
        == 4
    )


@pytest.mark.asyncio
async def test_context_builder_receives_reranked_evidence():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    reranked = [
        make_reranked_evidence(
            content="Reranked evidence",
            rerank_score=0.95,
        )
    ]

    service.reranker.rerank = (
        AsyncMock(
            return_value=reranked
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The answer is supported. "
                "[Evidence 1]"
            )
        )
    )

    with patch(
        "app.rag.service.ContextBuilder.build",
        return_value="built context",
    ) as mock_builder:

        with patch(
            "app.rag.service.build_rag_prompt",
            return_value="built prompt",
        ):

            await service.answer(
                question="test question",
                tenant_id=TENANT_ID,
            )

    mock_builder.assert_called_once_with(
        reranked
    )


@pytest.mark.asyncio
async def test_reranker_empty_result_keeps_original_evidence():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.reranker.rerank = (
        AsyncMock(
            return_value=[]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The answer is supported. "
                "[Evidence 1]"
            )
        )
    )

    with patch(
        "app.rag.service.ContextBuilder.build",
        return_value="context",
    ) as mock_builder:

        with patch(
            "app.rag.service.build_rag_prompt",
            return_value="prompt",
        ):

            await service.answer(
                question="test question",
                tenant_id=TENANT_ID,
            )

    context_evidence = (
        mock_builder.call_args.args[0]
    )

    assert len(
        context_evidence
    ) == 1

    assert (
        context_evidence[0].content
        == "Important evidence."
    )


@pytest.mark.asyncio
async def test_llm_receives_built_prompt():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "Supported answer. "
                "[Evidence 1]"
            )
        )
    )

    with patch(
        "app.rag.service.ContextBuilder.build",
        return_value="BUILT CONTEXT",
    ):

        with patch(
            "app.rag.service.build_rag_prompt",
            return_value="BUILT PROMPT",
        ) as mock_prompt:

            await service.answer(
                question="My question",
                tenant_id=TENANT_ID,
            )

    mock_prompt.assert_called_once_with(
        question="My question",
        context="BUILT CONTEXT",
    )

    service.llm.generate.assert_awaited_once_with(
        "BUILT PROMPT"
    )


@pytest.mark.asyncio
async def test_empty_llm_answer_returns_insufficient_evidence():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value="   "
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []


@pytest.mark.asyncio
async def test_ungrounded_answer_returns_insufficient_evidence():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "This answer has no evidence citation."
            )
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []


@pytest.mark.asyncio
async def test_insufficient_evidence_answer_is_accepted():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                INSUFFICIENT_EVIDENCE_RESPONSE
            )
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []


@pytest.mark.asyncio
async def test_invalid_evidence_reference_returns_insufficient_evidence():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The answer is supported. "
                "[Evidence 99]"
            )
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == INSUFFICIENT_EVIDENCE_RESPONSE
    )

    assert citations == []


@pytest.mark.asyncio
async def test_valid_evidence_reference_creates_citation():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The policy requires approval. "
                "[Evidence 1]"
            )
        )
    )

    answer, citations = await service.answer(
        question="What does the policy require?",
        tenant_id=TENANT_ID,
    )

    assert (
        answer
        == (
            "The policy requires approval. "
            "[Evidence 1]"
        )
    )

    assert len(citations) == 1

    citation = citations[0]

    assert (
        citation.document_name
        == "policy.pdf"
    )

    assert (
        citation.page_number
        == 3
    )

    assert (
        citation.rrf_score
        == 0.8
    )

    assert (
        citation.vector_distance
        == 0.1
    )

    assert (
        citation.lexical_score
        == 0.8
    )


@pytest.mark.asyncio
async def test_multiple_evidence_references_create_multiple_citations():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[
                make_hybrid_result(
                    content="First evidence",
                    document_name="first.pdf",
                    chunk_index=0,
                    page_number=1,
                    rrf_score=0.9,
                ),
                make_hybrid_result(
                    content="Second evidence",
                    document_name="second.pdf",
                    chunk_index=1,
                    page_number=5,
                    rrf_score=0.8,
                ),
            ]
        )
    )

    service.reranker.rerank = (
        AsyncMock(
            side_effect=lambda **kwargs: kwargs[
                "evidence"
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The first rule applies "
                "[Evidence 1]. "
                "The second rule also applies "
                "[Evidence 2]."
            )
        )
    )

    answer, citations = await service.answer(
        question="What are the rules?",
        tenant_id=TENANT_ID,
    )

    assert len(citations) == 2

    document_names = {
        citation.document_name
        for citation in citations
    }

    assert document_names == {
        "first.pdf",
        "second.pdf",
    }


@pytest.mark.asyncio
async def test_duplicate_evidence_references_are_not_duplicated_in_citations():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The policy says this "
                "[Evidence 1]. "
                "It also confirms this "
                "[Evidence 1]."
            )
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert (
        len(citations)
        == 1
    )


@pytest.mark.asyncio
async def test_question_is_stripped_before_processing():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "Supported answer. "
                "[Evidence 1]"
            )
        )
    )

    await service.answer(
        question="   test question   ",
        tenant_id=TENANT_ID,
    )

    service.query_decomposer.decompose.assert_awaited_once_with(
        "test question"
    )


@pytest.mark.asyncio
async def test_evidence_page_number_is_read_from_metadata():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[
                make_hybrid_result(
                    content="Evidence content",
                    document_name="test.pdf",
                    page_number=42,
                    chunk_index=7,
                    rrf_score=0.9,
                )
            ]
        )
    )

    service.reranker.rerank = (
        AsyncMock(
            side_effect=lambda **kwargs: kwargs[
                "evidence"
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "Supported answer [Evidence 1]"
            )
        )
    )

    await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    evidence = (
        service.reranker.rerank.await_args.kwargs[
            "evidence"
        ]
    )

    assert (
        evidence[0].page_number
        == 42
    )

    assert (
        evidence[0].chunk_index
        == 7
    )


@pytest.mark.asyncio
async def test_missing_page_metadata_becomes_none():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.hybrid_search.search = (
        AsyncMock(
            return_value=[
                make_hybrid_result(
                    content="Evidence content",
                    document_name="test.txt",
                    page_number=None,
                    chunk_index=0,
                    rrf_score=0.9,
                )
            ]
        )
    )

    service.reranker.rerank = (
        AsyncMock(
            side_effect=lambda **kwargs: kwargs[
                "evidence"
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "Supported answer [Evidence 1]"
            )
        )
    )

    await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    evidence = (
        service.reranker.rerank.await_args.kwargs[
            "evidence"
        ]
    )

    assert (
        evidence[0].page_number
        is None
    )


@pytest.mark.asyncio
async def test_final_citation_preserves_rerank_score():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    reranked = [
        make_reranked_evidence(
            content="Reranked evidence",
            document_name="policy.pdf",
            page_number=4,
            rrf_score=0.8,
            rerank_score=0.97,
        )
    ]

    service.reranker.rerank = (
        AsyncMock(
            return_value=reranked
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "The answer is supported "
                "[Evidence 1]"
            )
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert len(citations) == 1

    assert (
        citations[0].rerank_score
        == 0.97
    )


@pytest.mark.asyncio
async def test_final_citation_deduplicates_same_document_and_content():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    evidence_one = make_reranked_evidence(
        content="Same content.",
        document_name="policy.pdf",
        page_number=1,
        chunk_index=0,
        rrf_score=0.9,
        rerank_score=0.95,
    )

    evidence_two = evidence_one.model_copy(
        update={
            "chunk_id": uuid.uuid4(),
            "document_id": uuid.uuid4(),
            "page_number": 2,
            "chunk_index": 1,
            "rrf_score": 0.8,
            "rerank_score": 0.80,
        }
    )

    service.reranker.rerank = (
        AsyncMock(
            return_value=[
                evidence_one,
                evidence_two,
            ]
        )
    )

    service.llm.generate = (
        AsyncMock(
            return_value=(
                "Both references point to the same "
                "content [Evidence 1] [Evidence 2]"
            )
        )
    )

    answer, citations = await service.answer(
        question="test question",
        tenant_id=TENANT_ID,
    )

    assert len(citations) == 1

    assert (
        citations[0].document_name
        == "policy.pdf"
    )

    assert (
        citations[0].page_number
        == 1
    )


@pytest.mark.asyncio
async def test_llm_exception_propagates():

    service = make_service()

    configure_basic_pipeline(
        service
    )

    service.llm.generate = (
        AsyncMock(
            side_effect=RuntimeError(
                "Gemini unavailable"
            )
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Gemini unavailable",
    ):

        await service.answer(
            question="test question",
            tenant_id=TENANT_ID,
        )