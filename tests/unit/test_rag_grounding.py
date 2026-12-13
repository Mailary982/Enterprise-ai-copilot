import uuid

from app.rag.grounding import (
    GroundingValidator,
)
from app.rag.schemas import (
    RetrievedEvidence,
)


def make_evidence(
    count: int = 3,
) -> list[RetrievedEvidence]:

    return [
        RetrievedEvidence(
            chunk_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            document_name=f"document_{index}.pdf",
            page_number=index,
            chunk_index=index,
            content=f"Evidence content {index}",
            vector_distance=0.1,
            lexical_score=0.9,
            rrf_score=0.9,
        )
        for index in range(
            1,
            count + 1,
        )
    ]


def test_extract_single_evidence_reference() -> None:

    answer = (
        "The refund period is 30 days "
        "[Evidence 1]."
    )

    ids = (
        GroundingValidator.extract_evidence_ids(
            answer
        )
    )

    assert ids == [1]


def test_extract_multiple_evidence_references() -> None:

    answer = (
        "The P1 response target is 30 minutes "
        "[Evidence 1, Evidence 2]."
    )

    ids = (
        GroundingValidator.extract_evidence_ids(
            answer
        )
    )

    assert ids == [1, 2]


def test_extract_multiple_separate_blocks() -> None:

    answer = (
        "The response target is 30 minutes "
        "[Evidence 1]. "
        "The meal allowance is INR 900 "
        "[Evidence 2]."
    )

    ids = (
        GroundingValidator.extract_evidence_ids(
            answer
        )
    )

    assert ids == [1, 2]


def test_duplicate_evidence_reference_is_removed() -> None:

    answer = (
        "The policy applies to employees "
        "[Evidence 1]. "
        "This is also stated in the policy "
        "[Evidence 1]."
    )

    ids = (
        GroundingValidator.extract_evidence_ids(
            answer
        )
    )

    assert ids == [1]


def test_validate_single_evidence() -> None:

    evidence = make_evidence()

    answer = (
        "The refund period is 30 days "
        "[Evidence 1]."
    )

    selected = (
        GroundingValidator.validate(
            answer=answer,
            evidence=evidence,
        )
    )

    assert len(selected) == 1

    assert (
        selected[0].document_name
        == "document_1.pdf"
    )


def test_validate_multiple_evidence() -> None:

    evidence = make_evidence()

    answer = (
        "The response target is 30 minutes "
        "[Evidence 1, Evidence 2]."
    )

    selected = (
        GroundingValidator.validate(
            answer=answer,
            evidence=evidence,
        )
    )

    assert len(selected) == 2

    assert (
        selected[0].document_name
        == "document_1.pdf"
    )

    assert (
        selected[1].document_name
        == "document_2.pdf"
    )


def test_invalid_evidence_reference_is_rejected() -> None:

    evidence = make_evidence()

    answer = (
        "This is supported by "
        "[Evidence 99]."
    )

    selected = (
        GroundingValidator.validate(
            answer=answer,
            evidence=evidence,
        )
    )

    assert selected == []


def test_mixed_valid_and_invalid_references() -> None:

    evidence = make_evidence()

    answer = (
        "This is supported by "
        "[Evidence 1, Evidence 99]."
    )

    selected = (
        GroundingValidator.validate(
            answer=answer,
            evidence=evidence,
        )
    )

    assert len(selected) == 1

    assert (
        selected[0].document_name
        == "document_1.pdf"
    )


def test_grounded_answer() -> None:

    evidence = make_evidence()

    answer = (
        "The answer is supported by "
        "[Evidence 1]."
    )

    assert (
        GroundingValidator.is_grounded(
            answer=answer,
            evidence=evidence,
        )
        is True
    )


def test_grounded_answer_with_multiple_sources() -> None:

    evidence = make_evidence()

    answer = (
        "The response target is 30 minutes "
        "[Evidence 1, Evidence 2]."
    )

    assert (
        GroundingValidator.is_grounded(
            answer=answer,
            evidence=evidence,
        )
        is True
    )


def test_insufficient_evidence() -> None:

    evidence = make_evidence()

    answer = (
        "I couldn't find sufficient evidence "
        "in the available documents to answer "
        "this question."
    )

    assert (
        GroundingValidator.is_grounded(
            answer=answer,
            evidence=evidence,
        )
        is True
    )

    assert (
        GroundingValidator.is_insufficient_evidence(
            answer
        )
        is True
    )


def test_answer_without_citation_is_not_grounded() -> None:

    evidence = make_evidence()

    answer = (
        "The refund period is 30 days."
    )

    assert (
        GroundingValidator.is_grounded(
            answer=answer,
            evidence=evidence,
        )
        is False
    )