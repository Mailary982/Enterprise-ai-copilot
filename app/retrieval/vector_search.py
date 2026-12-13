import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.models.document import (
    Document,
    DocumentStatus,
)
from app.models.document_chunk import (
    DocumentChunk,
)


@dataclass(frozen=True)
class VectorSearchResult:
    chunk: DocumentChunk
    document_name: str
    distance: float

    # Metadata used by the retrieval pipeline.
    #
    # Defaults preserve compatibility with callers/tests that
    # only provide the core vector-search fields.
    rank: int = 0
    source: str = "vector"
    score: float = 0.0


class VectorSearch:

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:

        self.session = session

        settings = get_settings()

        self.max_cosine_distance = (
            settings.rag_max_cosine_distance
        )

    async def search(
        self,
        query_embedding: list[float],
        tenant_id: uuid.UUID,
        top_k: int,
    ) -> list[VectorSearchResult]:

        distance = (
            DocumentChunk.embedding.cosine_distance(
                query_embedding
            )
        )

        query = (
            select(
                DocumentChunk,
                Document.name,
                distance.label("distance"),
            )
            .join(
                Document,
                Document.id
                == DocumentChunk.document_id,
            )
            .where(
                DocumentChunk.tenant_id == tenant_id,
                Document.tenant_id == tenant_id,
                Document.status
                == DocumentStatus.INDEXED,
                DocumentChunk.embedding.is_not(None),
                distance
                <= self.max_cosine_distance,
            )
            .order_by(
                distance.asc()
            )
            .limit(top_k)
        )

        result = await self.session.execute(
            query
        )

        rows = result.all()

        return [
            VectorSearchResult(
                chunk=row[0],
                document_name=row[1],
                distance=float(row[2]),
                rank=index,
                source="vector",
                score=float(row[2]),
            )
            for index, row in enumerate(
                rows,
                start=1,
            )
        ]