import json
from dataclasses import dataclass

from google import genai
from google.genai import types
from google.genai.errors import (
    ClientError,
    ServerError,
)
from pydantic import BaseModel, Field

from app.config.settings import get_settings
from app.rag.schemas import RetrievedEvidence


class RerankItem(BaseModel):

    evidence_id: int = Field(
        description=(
            "The 1-based evidence ID from "
            "the provided evidence list."
        )
    )

    score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Relevance score between 0.0 and 1.0."
        ),
    )


class RerankResponse(BaseModel):

    rankings: list[RerankItem]


@dataclass(frozen=True)
class RerankResult:

    evidence_id: int

    score: float


class GeminiReranker:

    def __init__(self) -> None:

        settings = get_settings()

        if not settings.gemini_api_key:

            raise ValueError(
                "Gemini API key is not configured."
            )

        self.client = genai.Client(
            api_key=settings.gemini_api_key
        )

        self.model = (
            settings.gemini_model
        )

    async def rerank(
        self,
        query: str,
        evidence: list[RetrievedEvidence],
        top_k: int,
    ) -> list[RetrievedEvidence]:

        if not evidence:
            return []

        if top_k <= 0:
            return []

        prompt = self._build_prompt(
            query=query,
            evidence=evidence,
        )

        try:

            response = (
                await self.client.aio.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type=(
                            "application/json"
                        ),
                        response_schema=(
                            RerankResponse
                        ),
                    ),
                )
            )

        except ClientError as exc:

            print(
                "\n"
                "========== GEMINI RERANKER ERROR "
                "=========="
            )

            print(
                f"Type: {type(exc).__name__}"
            )

            print(
                f"Code: {getattr(exc, 'code', None)}"
            )

            print(
                f"Message: {exc}"
            )

            print(
                "======================================"
                "============\n"
            )

            return self._fallback(
                evidence=evidence,
                top_k=top_k,
            )

        except ServerError as exc:

            print(
                "\n"
                "====== GEMINI RERANKER SERVER ERROR "
                "======"
            )

            print(
                f"Type: {type(exc).__name__}"
            )

            print(
                f"Code: {getattr(exc, 'code', None)}"
            )

            print(
                f"Message: {exc}"
            )

            print(
                "======================================"
                "============\n"
            )

            return self._fallback(
                evidence=evidence,
                top_k=top_k,
            )

        except Exception as exc:

            print(
                "\n"
                "====== GEMINI RERANKER UNEXPECTED "
                "ERROR ======"
            )

            print(
                f"Type: {type(exc).__name__}"
            )

            print(
                f"Message: {exc}"
            )

            print(
                "======================================"
                "============\n"
            )

            return self._fallback(
                evidence=evidence,
                top_k=top_k,
            )

        text = getattr(
            response,
            "text",
            None,
        )

        if (
            not text
            or not text.strip()
        ):

            return self._fallback(
                evidence=evidence,
                top_k=top_k,
            )

        rankings = self._parse_response(
            text=text,
        )

        if not rankings:

            return self._fallback(
                evidence=evidence,
                top_k=top_k,
            )

        return self._apply_rankings(
            evidence=evidence,
            rankings=rankings,
            top_k=top_k,
        )

    @staticmethod
    def _build_prompt(
        query: str,
        evidence: list[RetrievedEvidence],
    ) -> str:

        sections: list[str] = []

        for index, item in enumerate(
            evidence,
            start=1,
        ):

            sections.append(
                "\n".join(
                    [
                        f"Evidence ID: {index}",
                        (
                            f"Document: "
                            f"{item.document_name}"
                        ),
                        (
                            f"Content: "
                            f"{item.content}"
                        ),
                    ]
                )
            )

        evidence_text = "\n\n".join(
            sections
        )

        return f"""
You are a retrieval reranking system.

Your task is to evaluate how relevant each
evidence chunk is to the user's question.

User question:
{query}

Evidence:
{evidence_text}

Scoring rules:

1.0 = directly answers the question
0.8-0.99 = highly relevant
0.5-0.79 = partially relevant
0.2-0.49 = weakly relevant
0.0-0.19 = irrelevant

Important rules:

- Evaluate ONLY relevance.
- Do not answer the user's question.
- Do not rewrite the evidence.
- Do not invent evidence.
- Every evidence ID must appear exactly once.
- Scores must be between 0.0 and 1.0.
""".strip()

    @staticmethod
    def _parse_response(
        text: str,
    ) -> list[RerankResult]:

        try:

            data = json.loads(
                text
            )

            parsed = (
                RerankResponse.model_validate(
                    data
                )
            )

        except Exception:

            return []

        results: list[
            RerankResult
        ] = []

        seen_ids: set[int] = set()

        for item in parsed.rankings:

            if (
                item.evidence_id
                in seen_ids
            ):

                return []

            seen_ids.add(
                item.evidence_id
            )

            results.append(
                RerankResult(
                    evidence_id=(
                        item.evidence_id
                    ),
                    score=float(
                        item.score
                    ),
                )
            )

        return results

    @staticmethod
    def _apply_rankings(
        evidence: list[RetrievedEvidence],
        rankings: list[RerankResult],
        top_k: int,
    ) -> list[RetrievedEvidence]:

        evidence_by_id = {
            index: item
            for index, item in enumerate(
                evidence,
                start=1,
            )
        }

        ranking_ids = {
            item.evidence_id
            for item in rankings
        }

        if ranking_ids != set(
            evidence_by_id.keys()
        ):

            return GeminiReranker._fallback(
                evidence=evidence,
                top_k=top_k,
            )

        ranked = sorted(
            rankings,
            key=lambda item: item.score,
            reverse=True,
        )

        results: list[
            RetrievedEvidence
        ] = []

        for item in ranked[:top_k]:

            original = evidence_by_id[
                item.evidence_id
            ]

            updated = original.model_copy(
                update={
                    "rerank_score": item.score,
                }
            )

            results.append(
                updated
            )

        return results

    @staticmethod
    def _fallback(
        evidence: list[RetrievedEvidence],
        top_k: int,
    ) -> list[RetrievedEvidence]:

        # -----------------------------------------
        # Gemini failed.
        #
        # Fall back to the original hybrid
        # retrieval ranking using RRF.
        # -----------------------------------------

        ranked = sorted(
            evidence,
            key=lambda item: item.rrf_score,
            reverse=True,
        )

        return ranked[:top_k]