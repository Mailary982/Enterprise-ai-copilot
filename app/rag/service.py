from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.gemini import GeminiEmbeddingProvider
from app.ai.llm.gemini import GeminiLLM
from app.config.settings import get_settings
from app.rag.context_builder import ContextBuilder
from app.rag.gemini_reranker import GeminiReranker
from app.rag.grounding import GroundingValidator
from app.rag.prompts import build_rag_prompt
from app.rag.query_decomposer import QueryDecomposer
from app.rag.schemas import Citation, RetrievedEvidence
from app.retrieval.hybrid_search import HybridSearch
from app.retrieval.lexical_search import LexicalSearch
from app.retrieval.vector_search import VectorSearch


logger = logging.getLogger(__name__)


INSUFFICIENT_EVIDENCE_RESPONSE = (
    "I couldn't find sufficient evidence in "
    "the available documents to answer this question."
)


class RAGService:

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:

        settings = get_settings()

        # -------------------------------------------------
        # AI providers
        # -------------------------------------------------

        self.embedding_provider = (
            GeminiEmbeddingProvider()
        )

        self.llm = GeminiLLM()

        self.reranker = GeminiReranker()

        self.query_decomposer = QueryDecomposer(
            self.llm
        )

        # -------------------------------------------------
        # Retrieval
        # -------------------------------------------------

        vector_search = VectorSearch(
            session=session
        )

        lexical_search = LexicalSearch(
            session=session
        )

        self.hybrid_search = HybridSearch(
            vector_search=vector_search,
            lexical_search=lexical_search,
        )

        # -------------------------------------------------
        # Retrieval configuration
        # -------------------------------------------------

        self.max_context_chunks = (
            settings.rag_max_context_chunks
        )

        self.rerank_top_k = (
            settings.rag_rerank_top_k
        )

    @staticmethod
    def _deduplicate_evidence(
        evidence: list[RetrievedEvidence],
    ) -> list[RetrievedEvidence]:

        deduplicated: list[RetrievedEvidence] = []

        seen: set[tuple[str, str]] = set()

        for item in evidence:

            normalized_document_name = (
                item.document_name
                .strip()
                .lower()
            )

            normalized_content = (
                " ".join(
                    item.content.split()
                )
            )

            key = (
                normalized_document_name,
                normalized_content,
            )

            if key in seen:
                continue

            seen.add(key)
            deduplicated.append(item)

        return deduplicated

    @staticmethod
    def _build_citations(
        evidence: list[RetrievedEvidence],
    ) -> list[Citation]:

        return [
            Citation(
                document_id=item.document_id,
                document_name=item.document_name,
                chunk_id=item.chunk_id,
                page_number=item.page_number,
                vector_distance=item.vector_distance,
                lexical_score=item.lexical_score,
                rrf_score=item.rrf_score,
                rerank_score=item.rerank_score,
            )
            for item in evidence
        ]

    async def _retrieve(
        self,
        question: str,
        tenant_id: uuid.UUID,
    ) -> tuple[
        list[RetrievedEvidence],
        dict[str, float],
    ]:

        retrieval_question = question.strip()

        metrics: dict[str, float] = {}

        if not retrieval_question:
            return [], metrics

        # =================================================
        # 1. Query decomposition
        # =================================================

        decomposition_start = time.perf_counter()

        queries = await self.query_decomposer.decompose(
            retrieval_question
        )

        metrics["decomposition_ms"] = (
            time.perf_counter()
            - decomposition_start
        ) * 1000

        if not queries:
            return [], metrics

        # =================================================
        # 2. Embed and retrieve every decomposed query
        # =================================================

        all_results = []

        embedding_ms = 0.0
        retrieval_ms = 0.0

        for decomposed_query in queries:

            retrieval_query = (
                decomposed_query.query.strip()
            )

            if not retrieval_query:
                continue

            # -------------------------------------------------
            # 2a. Embedding
            # -------------------------------------------------

            embedding_start = time.perf_counter()

            query_embedding = (
                await self.embedding_provider.embed(
                    retrieval_query
                )
            )

            embedding_ms += (
                time.perf_counter()
                - embedding_start
            ) * 1000

            # -------------------------------------------------
            # 2b. Hybrid retrieval
            # -------------------------------------------------

            retrieval_start = time.perf_counter()

            results = await self.hybrid_search.search(
                query=retrieval_query,
                query_embedding=query_embedding,
                tenant_id=tenant_id,
            )

            retrieval_ms += (
                time.perf_counter()
                - retrieval_start
            ) * 1000

            all_results.extend(results)

        metrics["embedding_ms"] = embedding_ms
        metrics["retrieval_ms"] = retrieval_ms

        if not all_results:
            return [], metrics

        # =================================================
        # 3. Convert retrieval results to evidence
        # =================================================

        evidence: list[RetrievedEvidence] = []

        for item in all_results:

            chunk = item.chunk

            page_number = None

            if getattr(
                chunk,
                "chunk_metadata",
                None,
            ):
                page_number = (
                    chunk.chunk_metadata.get(
                        "page_number"
                    )
                )

            evidence.append(
                RetrievedEvidence(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    document_name=item.document_name,
                    page_number=page_number,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    vector_distance=item.vector_score,
                    lexical_score=item.lexical_score,
                    rrf_score=item.rrf_score,
                )
            )

        # =================================================
        # 4. Deduplicate evidence from all queries
        # =================================================

        evidence = self._deduplicate_evidence(
            evidence
        )

        # =================================================
        # 5. RRF ordering before reranking
        # =================================================

        evidence.sort(
            key=lambda item: item.rrf_score,
            reverse=True,
        )

        # -------------------------------------------------
        # Keep the reranker candidate pool bounded by the
        # actual context capacity.
        #
        # This prevents sending more evidence to the
        # reranker than the generation stage can use.
        # -------------------------------------------------

        reranker_candidate_k = min(
            self.rerank_top_k,
            self.max_context_chunks,
            len(evidence),
        )

        if reranker_candidate_k <= 0:
            return [], metrics

        reranker_candidates = evidence[
            :reranker_candidate_k
        ]

        # =================================================
        # 6. Gemini semantic reranking
        # =================================================

        rerank_start = time.perf_counter()

        reranked_evidence = (
            await self.reranker.rerank(
                query=retrieval_question,
                evidence=reranker_candidates,
                top_k=self.rerank_top_k,
            )
        )

        metrics["rerank_ms"] = (
            time.perf_counter()
            - rerank_start
        ) * 1000

        # -------------------------------------------------
        # Safe fallback if reranker returns nothing
        # -------------------------------------------------

        if not reranked_evidence:
            reranked_evidence = (
                reranker_candidates[
                    : self.rerank_top_k
                ]
            )

        # =================================================
        # 7. Final context size
        # =================================================

        evidence = reranked_evidence[
            : self.max_context_chunks
        ]

        return evidence, metrics

    async def answer(
        self,
        question: str,
        tenant_id: uuid.UUID,
    ) -> tuple[str, list[Citation]]:

        total_start = time.perf_counter()

        question = question.strip()

        if not question:
            return (
                INSUFFICIENT_EVIDENCE_RESPONSE,
                [],
            )

        # =================================================
        # Retrieval + reranking
        # =================================================

        evidence, metrics = await self._retrieve(
            question=question,
            tenant_id=tenant_id,
        )

        if not evidence:

            logger.info(
                "rag_completed",
                extra={
                    "event": "rag_completed",
                    "stage": "no_results",
                    "decomposition_ms": round(
                        metrics.get(
                            "decomposition_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "embedding_ms": round(
                        metrics.get(
                            "embedding_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "retrieval_ms": round(
                        metrics.get(
                            "retrieval_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "rerank_ms": round(
                        metrics.get(
                            "rerank_ms",
                            0.0,
                        ),
                        2,
                    ),
                },
            )

            return (
                INSUFFICIENT_EVIDENCE_RESPONSE,
                [],
            )

        # =================================================
        # Context
        # =================================================

        context_start = time.perf_counter()

        context = ContextBuilder.build(
            evidence
        )

        metrics["context_ms"] = (
            time.perf_counter()
            - context_start
        ) * 1000

        # =================================================
        # Prompt
        # =================================================

        prompt_start = time.perf_counter()

        prompt = build_rag_prompt(
            question=question,
            context=context,
        )

        metrics["prompt_ms"] = (
            time.perf_counter()
            - prompt_start
        ) * 1000

        # =================================================
        # Generation
        # =================================================

        llm_start = time.perf_counter()

        answer = await self.llm.generate(
            prompt
        )

        metrics["llm_ms"] = (
            time.perf_counter()
            - llm_start
        ) * 1000

        answer = answer.strip()

        if not answer:
            return (
                INSUFFICIENT_EVIDENCE_RESPONSE,
                [],
            )

        # =================================================
        # Grounding
        # =================================================

        grounding_start = time.perf_counter()

        evidence_ids = (
            GroundingValidator.extract_evidence_ids(
                answer
            )
        )

        if (
            GroundingValidator.is_insufficient_evidence(
                answer
            )
            and not evidence_ids
        ):
            return (
                INSUFFICIENT_EVIDENCE_RESPONSE,
                [],
            )

        selected_evidence = (
            GroundingValidator.validate(
                answer=answer,
                evidence=evidence,
            )
        )

        metrics["grounding_ms"] = (
            time.perf_counter()
            - grounding_start
        ) * 1000

        if not selected_evidence:
            return (
                INSUFFICIENT_EVIDENCE_RESPONSE,
                [],
            )

        # -------------------------------------------------
        # Final citation deduplication
        # -------------------------------------------------

        selected_evidence = (
            self._deduplicate_evidence(
                selected_evidence
            )
        )

        citations = self._build_citations(
            selected_evidence
        )

        # =================================================
        # Final metrics
        # =================================================

        metrics["total_ms"] = (
            time.perf_counter()
            - total_start
        ) * 1000

        logger.info(
            "rag_completed",
            extra={
                "event": "rag_completed",
                "stage": "success",
                **{
                    key: round(value, 2)
                    for key, value in metrics.items()
                },
                "result_count": len(
                    selected_evidence
                ),
                "evidence_count": len(
                    evidence
                ),
                "citation_count": len(
                    citations
                ),
            },
        )

        return answer, citations

    async def answer_stream(
        self,
        question: str,
        tenant_id: uuid.UUID,
    ) -> AsyncIterator[dict[str, object]]:

        total_start = time.perf_counter()

        question = question.strip()

        if not question:
            yield {
                "type": "error",
                "message": INSUFFICIENT_EVIDENCE_RESPONSE,
            }
            return

        # =================================================
        # Retrieval + reranking
        # =================================================

        evidence, metrics = await self._retrieve(
            question=question,
            tenant_id=tenant_id,
        )

        if not evidence:

            yield {
                "type": "citations",
                "citations": [],
            }

            yield {
                "type": "done",
            }

            logger.info(
                "rag_stream_completed",
                extra={
                    "event": "rag_stream_completed",
                    "stage": "no_results",
                    "decomposition_ms": round(
                        metrics.get(
                            "decomposition_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "embedding_ms": round(
                        metrics.get(
                            "embedding_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "retrieval_ms": round(
                        metrics.get(
                            "retrieval_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "rerank_ms": round(
                        metrics.get(
                            "rerank_ms",
                            0.0,
                        ),
                        2,
                    ),
                    "total_ms": round(
                        (
                            time.perf_counter()
                            - total_start
                        )
                        * 1000,
                        2,
                    ),
                },
            )

            return

        # =================================================
        # Context
        # =================================================

        context_start = time.perf_counter()

        context = ContextBuilder.build(
            evidence
        )

        metrics["context_ms"] = (
            time.perf_counter()
            - context_start
        ) * 1000

        # =================================================
        # Prompt
        # =================================================

        prompt_start = time.perf_counter()

        prompt = build_rag_prompt(
            question=question,
            context=context,
        )

        metrics["prompt_ms"] = (
            time.perf_counter()
            - prompt_start
        ) * 1000

        # =================================================
        # Streaming generation
        # =================================================

        llm_start = time.perf_counter()

        full_answer = ""

        async for chunk in self.llm.generate_stream(
            prompt
        ):

            full_answer += chunk

            yield {
                "type": "token",
                "text": chunk,
            }

        metrics["llm_ms"] = (
            time.perf_counter()
            - llm_start
        ) * 1000

        full_answer = full_answer.strip()

        if not full_answer:

            yield {
                "type": "error",
                "message": INSUFFICIENT_EVIDENCE_RESPONSE,
            }

            return

        # =================================================
        # Grounding
        # =================================================

        grounding_start = time.perf_counter()

        evidence_ids = (
            GroundingValidator.extract_evidence_ids(
                full_answer
            )
        )

        if (
            GroundingValidator.is_insufficient_evidence(
                full_answer
            )
            and not evidence_ids
        ):

            metrics["grounding_ms"] = (
                time.perf_counter()
                - grounding_start
            ) * 1000

            yield {
                "type": "citations",
                "citations": [],
            }

            yield {
                "type": "done",
            }

            return

        selected_evidence = (
            GroundingValidator.validate(
                answer=full_answer,
                evidence=evidence,
            )
        )

        metrics["grounding_ms"] = (
            time.perf_counter()
            - grounding_start
        ) * 1000

        if not selected_evidence:

            yield {
                "type": "error",
                "message": INSUFFICIENT_EVIDENCE_RESPONSE,
            }

            return

        # -------------------------------------------------
        # Final citation deduplication
        # -------------------------------------------------

        selected_evidence = (
            self._deduplicate_evidence(
                selected_evidence
            )
        )

        citations = self._build_citations(
            selected_evidence
        )

        # =================================================
        # Final metrics
        # =================================================

        metrics["total_ms"] = (
            time.perf_counter()
            - total_start
        ) * 1000

        logger.info(
            "rag_stream_completed",
            extra={
                "event": "rag_stream_completed",
                "stage": "success",
                **{
                    key: round(value, 2)
                    for key, value in metrics.items()
                },
                "evidence_count": len(
                    evidence
                ),
                "citation_count": len(
                    citations
                ),
            },
        )

        # =================================================
        # Citations event
        # =================================================

        yield {
            "type": "citations",
            "citations": [
                {
                    "document_id": str(
                        citation.document_id
                    ),
                    "document_name": (
                        citation.document_name
                    ),
                    "chunk_id": str(
                        citation.chunk_id
                    ),
                    "page_number": (
                        citation.page_number
                    ),
                    "vector_distance": (
                        citation.vector_distance
                    ),
                    "lexical_score": (
                        citation.lexical_score
                    ),
                    "rrf_score": (
                        citation.rrf_score
                    ),
                    "rerank_score": (
                        citation.rerank_score
                    ),
                }
                for citation in citations
            ],
        }

        # =================================================
        # Done event
        # =================================================

        yield {
            "type": "done",
        }