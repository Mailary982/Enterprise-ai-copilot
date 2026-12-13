from app.rag.schemas import RetrievedEvidence


class BaselineReranker:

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

        ranked = sorted(
            evidence,
            key=lambda item: item.rrf_score,
            reverse=True,
        )

        return ranked[:top_k]