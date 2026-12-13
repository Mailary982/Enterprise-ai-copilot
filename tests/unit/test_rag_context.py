import uuid

from app.rag.context_builder import (
    ContextBuilder,
)
from app.rag.schemas import (
    RetrievedEvidence,
)


def make_evidence(
    document_name: str,
    content: str,
    page_number: int | None,
    chunk_index: int,
    rrf_score: float,
) -> RetrievedEvidence:

    return RetrievedEvidence(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name=document_name,
        page_number=page_number,
        chunk_index=chunk_index,
        content=content,
        vector_distance=0.10,
        lexical_score=1.0,
        rrf_score=rrf_score,
        rerank_score=None,
    )


def test_context_builder_returns_empty_string_for_no_evidence():

    result = ContextBuilder.build(
        evidence=[]
    )

    assert result == ""


def test_context_builder_builds_single_evidence_section():

    evidence = [
        make_evidence(
            document_name="Support_SLA.pdf",
            content="P1 incidents must receive a response within 30 minutes.",
            page_number=4,
            chunk_index=2,
            rrf_score=0.123456,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    expected = (
        "[Evidence 1]\n"
        "Document: Support_SLA.pdf\n"
        "Page: 4\n"
        "Chunk: 2\n"
        "Relevance: 0.123\n"
        "\n"
        "P1 incidents must receive a response within 30 minutes."
    )

    assert result == expected


def test_context_builder_numbers_multiple_evidence_items():

    evidence = [
        make_evidence(
            document_name="Support_SLA.pdf",
            content="P1 response target is 30 minutes.",
            page_number=4,
            chunk_index=0,
            rrf_score=0.900,
        ),
        make_evidence(
            document_name="Travel_Policy.pdf",
            content="Domestic meal allowance is INR 900.",
            page_number=8,
            chunk_index=3,
            rrf_score=0.700,
        ),
        make_evidence(
            document_name="Leave_Policy.pdf",
            content="Employees receive 18 annual leave days.",
            page_number=2,
            chunk_index=1,
            rrf_score=0.500,
        ),
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert "[Evidence 1]" in result
    assert "[Evidence 2]" in result
    assert "[Evidence 3]" in result

    assert (
        "Document: Support_SLA.pdf"
        in result
    )

    assert (
        "Document: Travel_Policy.pdf"
        in result
    )

    assert (
        "Document: Leave_Policy.pdf"
        in result
    )


def test_context_builder_preserves_evidence_order():

    first = make_evidence(
        document_name="First.pdf",
        content="First content.",
        page_number=1,
        chunk_index=0,
        rrf_score=0.100,
    )

    second = make_evidence(
        document_name="Second.pdf",
        content="Second content.",
        page_number=2,
        chunk_index=1,
        rrf_score=0.900,
    )

    third = make_evidence(
        document_name="Third.pdf",
        content="Third content.",
        page_number=3,
        chunk_index=2,
        rrf_score=0.500,
    )

    result = ContextBuilder.build(
        evidence=[
            first,
            second,
            third,
        ]
    )

    first_position = result.index(
        "[Evidence 1]"
    )

    second_position = result.index(
        "[Evidence 2]"
    )

    third_position = result.index(
        "[Evidence 3]"
    )

    assert (
        first_position
        < second_position
        < third_position
    )


def test_context_builder_does_not_sort_by_relevance():

    low_score = make_evidence(
        document_name="Low.pdf",
        content="Low score evidence.",
        page_number=1,
        chunk_index=0,
        rrf_score=0.100,
    )

    high_score = make_evidence(
        document_name="High.pdf",
        content="High score evidence.",
        page_number=2,
        chunk_index=1,
        rrf_score=0.900,
    )

    result = ContextBuilder.build(
        evidence=[
            low_score,
            high_score,
        ]
    )

    first_position = result.index(
        "Document: Low.pdf"
    )

    second_position = result.index(
        "Document: High.pdf"
    )

    assert (
        first_position
        < second_position
    )


def test_context_builder_handles_unknown_page_number():

    evidence = [
        make_evidence(
            document_name="document.txt",
            content="Some text content.",
            page_number=None,
            chunk_index=0,
            rrf_score=0.500,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "Page: Unknown"
        in result
    )


def test_context_builder_strips_content_whitespace():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content=(
                "   \n"
                "  Important content  \n"
                "  "
            ),
            page_number=1,
            chunk_index=0,
            rrf_score=0.500,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "Important content"
        in result
    )

    assert (
        "  Important content  "
        not in result
    )


def test_context_builder_formats_relevance_to_three_decimals():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content="Test content.",
            page_number=1,
            chunk_index=0,
            rrf_score=0.123456789,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "Relevance: 0.123"
        in result
    )


def test_context_builder_formats_rounding_correctly():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content="Test content.",
            page_number=1,
            chunk_index=0,
            rrf_score=0.9999,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "Relevance: 1.000"
        in result
    )


def test_context_builder_includes_chunk_index():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content="Chunk content.",
            page_number=5,
            chunk_index=17,
            rrf_score=0.400,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "Chunk: 17"
        in result
    )


def test_context_builder_separates_multiple_sections():

    evidence = [
        make_evidence(
            document_name="first.pdf",
            content="First content.",
            page_number=1,
            chunk_index=0,
            rrf_score=0.800,
        ),
        make_evidence(
            document_name="second.pdf",
            content="Second content.",
            page_number=2,
            chunk_index=1,
            rrf_score=0.600,
        ),
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "First content.\n\n[Evidence 2]"
        in result
    )


def test_context_builder_does_not_include_document_ids():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content="Test content.",
            page_number=1,
            chunk_index=0,
            rrf_score=0.500,
        )
    ]

    document_id = evidence[0].document_id

    result = ContextBuilder.build(
        evidence
    )

    assert str(document_id) not in result


def test_context_builder_does_not_include_chunk_ids():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content="Test content.",
            page_number=1,
            chunk_index=0,
            rrf_score=0.500,
        )
    ]

    chunk_id = evidence[0].chunk_id

    result = ContextBuilder.build(
        evidence
    )

    assert str(chunk_id) not in result


def test_context_builder_handles_zero_relevance():

    evidence = [
        make_evidence(
            document_name="test.pdf",
            content="Test content.",
            page_number=1,
            chunk_index=0,
            rrf_score=0.0,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        "Relevance: 0.000"
        in result
    )


def test_context_builder_handles_long_content():

    long_content = (
        "Enterprise policy content. "
        * 100
    )

    evidence = [
        make_evidence(
            document_name="large.pdf",
            content=long_content,
            page_number=10,
            chunk_index=5,
            rrf_score=0.750,
        )
    ]

    result = ContextBuilder.build(
        evidence
    )

    assert (
        long_content.strip()
        in result
    )