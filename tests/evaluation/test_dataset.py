import json
import uuid

import pytest

from app.evaluation.dataset import (
    EvaluationDatasetError,
    EvaluationDatasetLoader,
)


def make_id(value: int) -> str:
    return (
        f"00000000-0000-0000-0000-{value:012d}"
    )


def test_load_empty_dataset():

    cases = (
        EvaluationDatasetLoader.from_dict(
            {
                "cases": []
            }
        )
    )

    assert cases == []


def test_load_valid_case():

    chunk_id = make_id(1)
    citation_id = make_id(2)

    cases = (
        EvaluationDatasetLoader.from_dict(
            {
                "cases": [
                    {
                        "case_id": "case_001",
                        "question": (
                            "What is the "
                            "P1 response target?"
                        ),
                        "expected_chunk_ids": [
                            chunk_id
                        ],
                        "expected_answer": (
                            "30 minutes"
                        ),
                        "expected_citations": [
                            citation_id
                        ],
                    }
                ]
            }
        )
    )

    assert len(cases) == 1

    case = cases[0]

    assert case.case_id == "case_001"

    assert case.question == (
        "What is the P1 response target?"
    )

    assert case.expected_chunk_ids == frozenset(
        {uuid.UUID(chunk_id)}
    )

    assert case.expected_answer == (
        "30 minutes"
    )

    assert case.expected_citations == frozenset(
        {uuid.UUID(citation_id)}
    )


def test_question_is_stripped():

    cases = (
        EvaluationDatasetLoader.from_dict(
            {
                "cases": [
                    {
                        "case_id": "case_001",
                        "question": (
                            "   What is the policy?   "
                        ),
                    }
                ]
            }
        )
    )

    assert cases[0].question == (
        "What is the policy?"
    )


def test_empty_case_id_is_rejected():

    with pytest.raises(
        EvaluationDatasetError,
        match="case_id",
    ):
        EvaluationDatasetLoader.from_dict(
            {
                "cases": [
                    {
                        "case_id": "   ",
                        "question": "Question",
                    }
                ]
            }
        )


def test_empty_question_is_rejected():

    with pytest.raises(
        EvaluationDatasetError,
        match="question",
    ):
        EvaluationDatasetLoader.from_dict(
            {
                "cases": [
                    {
                        "case_id": "case_001",
                        "question": "   ",
                    }
                ]
            }
        )


def test_duplicate_case_ids_are_rejected():

    with pytest.raises(
        EvaluationDatasetError,
        match="Duplicate case_id",
    ):
        EvaluationDatasetLoader.from_dict(
            {
                "cases": [
                    {
                        "case_id": "case_001",
                        "question": "Question one",
                    },
                    {
                        "case_id": "case_001",
                        "question": "Question two",
                    },
                ]
            }
        )


def test_invalid_chunk_uuid_is_rejected():

    with pytest.raises(
        EvaluationDatasetError,
        match="invalid UUID",
    ):
        EvaluationDatasetLoader.from_dict(
            {
                "cases": [
                    {
                        "case_id": "case_001",
                        "question": "Question",
                        "expected_chunk_ids": [
                            "not-a-uuid"
                        ],
                    }
                ]
            }
        )


def test_invalid_root_is_rejected():

    with pytest.raises(
        EvaluationDatasetError,
        match="root must be an object",
    ):
        EvaluationDatasetLoader.from_dict(
            []
        )


def test_missing_cases_is_rejected():

    with pytest.raises(
        EvaluationDatasetError,
        match="cases",
    ):
        EvaluationDatasetLoader.from_dict(
            {}
        )


def test_load_from_json_file(
    tmp_path,
):

    dataset_path = (
        tmp_path / "evaluation.json"
    )

    dataset_path.write_text(
        json.dumps(
            {
                "cases": [
                    {
                        "case_id": "case_001",
                        "question": "What is P1?",
                        "expected_chunk_ids": [
                            make_id(1)
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    cases = (
        EvaluationDatasetLoader.load(
            dataset_path
        )
    )

    assert len(cases) == 1

    assert cases[0].case_id == "case_001"


def test_missing_dataset_file_is_rejected(
    tmp_path,
):

    dataset_path = (
        tmp_path / "missing.json"
    )

    with pytest.raises(
        EvaluationDatasetError,
        match="does not exist",
    ):
        EvaluationDatasetLoader.load(
            dataset_path
        )


def test_invalid_json_file_is_rejected(
    tmp_path,
):

    dataset_path = (
        tmp_path / "invalid.json"
    )

    dataset_path.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    with pytest.raises(
        EvaluationDatasetError,
        match="invalid JSON",
    ):
        EvaluationDatasetLoader.load(
            dataset_path
        )