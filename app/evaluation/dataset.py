from __future__ import annotations

import json
import uuid
from pathlib import Path

from app.evaluation.schemas import EvaluationCase


class EvaluationDatasetError(ValueError):
    """Raised when an evaluation dataset is invalid."""


class EvaluationDatasetLoader:
    """
    Loads deterministic RAG evaluation cases from JSON.

    Expected JSON format:

    {
        "cases": [
            {
                "case_id": "case_001",
                "question": "What is the P1 response target?",
                "expected_chunk_ids": [
                    "00000000-0000-0000-0000-000000000001"
                ],
                "expected_answer": "30 minutes",
                "expected_citations": [
                    "00000000-0000-0000-0000-000000000001"
                ]
            }
        ]
    }
    """

    @staticmethod
    def load(
        path: str | Path,
    ) -> list[EvaluationCase]:

        dataset_path = Path(path)

        if not dataset_path.exists():
            raise EvaluationDatasetError(
                f"Evaluation dataset does not exist: "
                f"{dataset_path}"
            )

        if not dataset_path.is_file():
            raise EvaluationDatasetError(
                f"Evaluation dataset is not a file: "
                f"{dataset_path}"
            )

        try:
            raw_text = dataset_path.read_text(
                encoding="utf-8"
            )
        except OSError as exc:
            raise EvaluationDatasetError(
                f"Unable to read evaluation dataset: "
                f"{dataset_path}"
            ) from exc

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise EvaluationDatasetError(
                "Evaluation dataset contains invalid JSON."
            ) from exc

        return EvaluationDatasetLoader.from_dict(
            data
        )

    @staticmethod
    def from_dict(
        data: object,
    ) -> list[EvaluationCase]:

        if not isinstance(data, dict):
            raise EvaluationDatasetError(
                "Evaluation dataset root must be an object."
            )

        raw_cases = data.get("cases")

        if not isinstance(raw_cases, list):
            raise EvaluationDatasetError(
                "Evaluation dataset must contain "
                "a 'cases' list."
            )

        cases: list[EvaluationCase] = []

        seen_case_ids: set[str] = set()

        for index, raw_case in enumerate(
            raw_cases,
            start=1,
        ):

            if not isinstance(raw_case, dict):
                raise EvaluationDatasetError(
                    f"Case {index} must be an object."
                )

            case = (
                EvaluationDatasetLoader._parse_case(
                    raw_case=raw_case,
                    index=index,
                )
            )

            if case.case_id in seen_case_ids:
                raise EvaluationDatasetError(
                    f"Duplicate case_id: "
                    f"{case.case_id}"
                )

            seen_case_ids.add(case.case_id)

            cases.append(case)

        return cases

    @staticmethod
    def _parse_case(
        raw_case: dict[str, object],
        index: int,
    ) -> EvaluationCase:

        case_id = raw_case.get("case_id")

        if not isinstance(case_id, str):
            raise EvaluationDatasetError(
                f"Case {index}: 'case_id' must be a string."
            )

        case_id = case_id.strip()

        if not case_id:
            raise EvaluationDatasetError(
                f"Case {index}: 'case_id' cannot be empty."
            )

        question = raw_case.get("question")

        if not isinstance(question, str):
            raise EvaluationDatasetError(
                f"Case {case_id}: "
                f"'question' must be a string."
            )

        question = question.strip()

        if not question:
            raise EvaluationDatasetError(
                f"Case {case_id}: "
                f"'question' cannot be empty."
            )

        expected_chunk_ids = (
            EvaluationDatasetLoader._parse_uuid_set(
                raw_case.get(
                    "expected_chunk_ids",
                    [],
                ),
                field_name="expected_chunk_ids",
                case_id=case_id,
            )
        )

        expected_citations = (
            EvaluationDatasetLoader._parse_uuid_set(
                raw_case.get(
                    "expected_citations",
                    [],
                ),
                field_name="expected_citations",
                case_id=case_id,
            )
        )

        expected_answer = raw_case.get(
            "expected_answer"
        )

        if expected_answer is not None:

            if not isinstance(
                expected_answer,
                str,
            ):
                raise EvaluationDatasetError(
                    f"Case {case_id}: "
                    f"'expected_answer' must be "
                    f"a string or null."
                )

            expected_answer = (
                expected_answer.strip()
            )

            if not expected_answer:
                expected_answer = None

        return EvaluationCase(
            case_id=case_id,
            question=question,
            expected_chunk_ids=(
                frozenset(expected_chunk_ids)
            ),
            expected_answer=expected_answer,
            expected_citations=(
                frozenset(expected_citations)
            ),
        )

    @staticmethod
    def _parse_uuid_set(
        value: object,
        field_name: str,
        case_id: str,
    ) -> set[uuid.UUID]:

        if not isinstance(value, list):
            raise EvaluationDatasetError(
                f"Case {case_id}: "
                f"'{field_name}' must be a list."
            )

        parsed: set[uuid.UUID] = set()

        for item in value:

            if not isinstance(item, str):
                raise EvaluationDatasetError(
                    f"Case {case_id}: "
                    f"'{field_name}' must contain "
                    f"UUID strings."
                )

            try:
                parsed.add(
                    uuid.UUID(item)
                )
            except ValueError as exc:
                raise EvaluationDatasetError(
                    f"Case {case_id}: "
                    f"invalid UUID in "
                    f"'{field_name}': {item}"
                ) from exc

        return parsed