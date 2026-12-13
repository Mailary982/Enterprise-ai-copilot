import re

from app.rag.schemas import RetrievedEvidence


class GroundingValidator:

    # Matches individual references anywhere in the answer:
    #
    # [Evidence 1]
    # [Evidence 2]
    # [Evidence 1, Evidence 2]
    #
    EVIDENCE_PATTERN = re.compile(
        r"Evidence\s+(\d+)",
        re.IGNORECASE,
    )

    INSUFFICIENT_EVIDENCE_PHRASES = (
        "i don't have enough evidence",
        "i don't have sufficient evidence",
        "insufficient evidence",
        "not enough evidence",
        "couldn't find sufficient evidence",
        "cannot find sufficient evidence",
    )

    @classmethod
    def extract_evidence_ids(
        cls,
        answer: str,
    ) -> list[int]:
        """
        Extract evidence numbers from the generated answer.

        Examples:

            [Evidence 1]
                -> [1]

            [Evidence 1, Evidence 2]
                -> [1, 2]

            [Evidence 2] and [Evidence 1]
                -> [2, 1]

        Duplicate evidence IDs are removed while preserving
        their original order.
        """

        matches = cls.EVIDENCE_PATTERN.findall(
            answer
        )

        evidence_ids: list[int] = []

        for match in matches:

            evidence_id = int(match)

            if evidence_id not in evidence_ids:
                evidence_ids.append(
                    evidence_id
                )

        return evidence_ids

    @classmethod
    def validate(
        cls,
        answer: str,
        evidence: list[RetrievedEvidence],
    ) -> list[RetrievedEvidence]:
        """
        Convert valid evidence references into the
        corresponding RetrievedEvidence objects.

        Invalid references such as [Evidence 99] are ignored
        when only fewer than 99 evidence items exist.
        """

        evidence_ids = (
            cls.extract_evidence_ids(
                answer
            )
        )

        selected: list[RetrievedEvidence] = []

        for evidence_id in evidence_ids:

            if (
                1
                <= evidence_id
                <= len(evidence)
            ):
                selected.append(
                    evidence[evidence_id - 1]
                )

        return selected

    @classmethod
    def is_insufficient_evidence(
        cls,
        answer: str,
    ) -> bool:
        """
        Detect whether Gemini explicitly states that
        the available evidence is insufficient.
        """

        normalized = (
            answer.strip().lower()
        )

        return any(
            phrase in normalized
            for phrase in (
                cls.INSUFFICIENT_EVIDENCE_PHRASES
            )
        )

    @classmethod
    def is_grounded(
        cls,
        answer: str,
        evidence: list[RetrievedEvidence],
    ) -> bool:
        """
        An answer is grounded when either:

        1. Gemini explicitly reports insufficient evidence, or
        2. The answer contains at least one valid evidence
           reference.
        """

        if cls.is_insufficient_evidence(
            answer
        ):
            return True

        selected = cls.validate(
            answer=answer,
            evidence=evidence,
        )

        return bool(selected)