import uuid
from dataclasses import dataclass

from sqlalchemy import (
    Float,
    func,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import (
    Document,
    DocumentStatus,
)
from app.models.document_chunk import (
    DocumentChunk,
)


@dataclass(frozen=True)
class LexicalSearchResult:
    chunk: DocumentChunk
    document_name: str
    score: float


class LexicalSearch:

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:

        self.session = session

    async def search(
        self,
        query: str,
        tenant_id: uuid.UUID,
        top_k: int,
    ) -> list[LexicalSearchResult]:

        query = query.strip()

        if not query:
            return []

        document_vector = func.to_tsvector(
            "english",
            DocumentChunk.content,
        )

        search_query = func.plainto_tsquery(
            "english",
            query,
        )

        score = func.ts_rank_cd(
            document_vector,
            search_query,
        )

        statement = (
            select(
                DocumentChunk,
                Document.name,
                score.cast(Float).label(
                    "score"
                ),
            )
            .join(
                Document,
                Document.id
                == DocumentChunk.document_id,
            )
            .where(
                DocumentChunk.tenant_id
                == tenant_id,
                Document.tenant_id
                == tenant_id,
                Document.status
                == DocumentStatus.INDEXED,
                document_vector
                .op("@@")(search_query),
            )
            .order_by(
                score.desc()
            )
            .limit(top_k)
        )

        result = await self.session.execute(
            statement
        )

        rows = result.all()

        return [
            LexicalSearchResult(
                chunk=row[0],
                document_name=row[1],
                score=float(row[2]),
            )
            for row in rows
        ]