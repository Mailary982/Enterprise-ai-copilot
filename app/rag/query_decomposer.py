from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.ai.llm.base import LLMProvider


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DecomposedQuery:
    """
    One query produced by the query decomposition stage.
    """

    query: str


class QueryDecomposer:
    """
    Decomposes complex questions into multiple retrieval queries.

    Query decomposition is an optimization, not a hard dependency.

    If the LLM is temporarily unavailable or returns invalid
    output, the original question is returned as a single
    DecomposedQuery so the normal RAG pipeline can continue.
    """

    MAX_QUERIES = 5

    def __init__(
        self,
        llm: LLMProvider,
    ) -> None:
        self.llm = llm

    async def decompose(
        self,
        question: str,
    ) -> list[DecomposedQuery]:
        """
        Decompose a question into retrieval queries.

        Falls back to the original question when:
        - the LLM is unavailable,
        - the LLM returns invalid JSON,
        - the response contains no valid queries.
        """

        normalized_question = question.strip()

        if not normalized_question:
            return []

        prompt = f"""
You are a query decomposition component for an enterprise
document retrieval system.

Break the user's question into up to {self.MAX_QUERIES}
independent search queries that can improve document retrieval.

Rules:
- Return ONLY valid JSON.
- The JSON must have exactly this structure:
  {{"queries": ["query 1", "query 2"]}}
- Preserve the original meaning.
- Do not answer the question.
- Do not add information that is not present in the question.
- For a simple question, return the original question as the
  only query.
- Remove duplicate queries.

User question:
{normalized_question}
""".strip()

        try:
            response = await self.llm.generate(prompt)

        except Exception as exc:
            logger.warning(
                "Query decomposition failed; "
                "falling back to original question. "
                "error_type=%s error=%s",
                type(exc).__name__,
                str(exc),
            )

            return [
                DecomposedQuery(
                    query=normalized_question
                )
            ]

        queries = self._parse_response(response)

        if not queries:
            logger.warning(
                "Query decomposition returned no valid queries; "
                "falling back to original question."
            )

            return [
                DecomposedQuery(
                    query=normalized_question
                )
            ]

        return queries[: self.MAX_QUERIES]

    @classmethod
    def _parse_response(
        cls,
        response: Any,
    ) -> list[DecomposedQuery]:
        """
        Parse and validate the LLM decomposition response.
        """

        text = cls._extract_text(response)

        if not text:
            return []

        text = text.strip()

        # Handle markdown JSON fences defensively.
        if text.startswith("```"):
            lines = text.splitlines()

            if (
                lines
                and lines[0].strip().startswith("```")
            ):
                lines = lines[1:]

            if (
                lines
                and lines[-1].strip() == "```"
            ):
                lines = lines[:-1]

            text = "\n".join(lines).strip()

        try:
            payload = json.loads(text)
        except (
            json.JSONDecodeError,
            TypeError,
        ):
            return []

        if not isinstance(payload, dict):
            return []

        raw_queries = payload.get("queries")

        if not isinstance(raw_queries, list):
            return []

        queries: list[DecomposedQuery] = []
        seen: set[str] = set()

        for item in raw_queries:
            if not isinstance(item, str):
                continue

            query = item.strip()

            if not query:
                continue

            normalized = query.casefold()

            if normalized in seen:
                continue

            seen.add(normalized)
            queries.append(DecomposedQuery(query=query))

            if len(queries) >= cls.MAX_QUERIES:
                break

        return queries

    @staticmethod
    def _extract_text(
        response: Any,
    ) -> str:
        """
        Extract generated text from the LLM response.

        Supports both a plain string response and common
        response objects exposing a `.text` attribute.
        """

        if response is None:
            return ""

        if isinstance(response, str):
            return response

        text = getattr(response, "text", None)

        if isinstance(text, str):
            return text

        return str(response)