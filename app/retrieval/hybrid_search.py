import uuid
from dataclasses import dataclass

from app.config.settings import get_settings
from app.models.document_chunk import DocumentChunk
from app.retrieval.lexical_search import (
    LexicalSearch,
    LexicalSearchResult,
)
from app.retrieval.vector_search import (
    VectorSearch,
    VectorSearchResult,
)


@dataclass(frozen=True)
class HybridSearchResult:

    chunk: DocumentChunk

    document_name: str

    rrf_score: float

    vector_rank: int | None

    lexical_rank: int | None

    vector_score: float | None

    lexical_score: float | None


class HybridSearch:

    def __init__(
        self,
        vector_search: VectorSearch,
        lexical_search: LexicalSearch,
    ) -> None:

        settings = get_settings()

        self.vector_search = vector_search

        self.lexical_search = lexical_search

        self.vector_candidates = (
            settings.rag_vector_candidates
        )

        self.lexical_candidates = (
            settings.rag_lexical_candidates
        )

        self.final_top_k = (
            settings.rag_final_top_k
        )

        self.rrf_k = (
            settings.rag_rrf_k
        )

    async def search(
        self,
        query: str,
        query_embedding: list[float],
        tenant_id: uuid.UUID,
    ) -> list[HybridSearchResult]:

        vector_results = (
            await self.vector_search.search(
                query_embedding=query_embedding,
                tenant_id=tenant_id,
                top_k=self.vector_candidates,
            )
        )

        lexical_results = (
            await self.lexical_search.search(
                query=query,
                tenant_id=tenant_id,
                top_k=self.lexical_candidates,
            )
        )

        return self._fuse_results(
            vector_results=vector_results,
            lexical_results=lexical_results,
        )

    def _fuse_results(
        self,
        vector_results: list[VectorSearchResult],
        lexical_results: list[LexicalSearchResult],
    ) -> list[HybridSearchResult]:

        fused: dict[
            uuid.UUID,
            dict,
        ] = {}

        # -----------------------------------------
        # Vector results
        # -----------------------------------------

        for rank, result in enumerate(
            vector_results,
            start=1,
        ):

            chunk_id = result.chunk.id

            entry = fused.setdefault(
                chunk_id,
                {
                    "chunk": result.chunk,
                    "document_name": result.document_name,
                    "rrf_score": 0.0,
                    "vector_rank": None,
                    "lexical_rank": None,
                    "vector_score": None,
                    "lexical_score": None,
                },
            )

            entry["vector_rank"] = rank

            entry["vector_score"] = (
                result.distance
            )

            entry["rrf_score"] += (
                1.0
                / (
                    self.rrf_k + rank
                )
            )

        # -----------------------------------------
        # Lexical results
        # -----------------------------------------

        for rank, result in enumerate(
            lexical_results,
            start=1,
        ):

            chunk_id = result.chunk.id

            entry = fused.setdefault(
                chunk_id,
                {
                    "chunk": result.chunk,
                    "document_name": result.document_name,
                    "rrf_score": 0.0,
                    "vector_rank": None,
                    "lexical_rank": None,
                    "vector_score": None,
                    "lexical_score": None,
                },
            )

            entry["lexical_rank"] = rank

            entry["lexical_score"] = (
                result.score
            )

            entry["rrf_score"] += (
                1.0
                / (
                    self.rrf_k + rank
                )
            )

        # -----------------------------------------
        # Sort by RRF score
        # -----------------------------------------

        ranked = sorted(
            fused.values(),
            key=lambda item: item[
                "rrf_score"
            ],
            reverse=True,
        )

        # -----------------------------------------
        # Convert to typed results
        # -----------------------------------------

        return [
            HybridSearchResult(
                chunk=item["chunk"],
                document_name=item[
                    "document_name"
                ],
                rrf_score=item[
                    "rrf_score"
                ],
                vector_rank=item[
                    "vector_rank"
                ],
                lexical_rank=item[
                    "lexical_rank"
                ],
                vector_score=item[
                    "vector_score"
                ],
                lexical_score=item[
                    "lexical_score"
                ],
            )
            for item in ranked[
                : self.final_top_k
            ]
        ]