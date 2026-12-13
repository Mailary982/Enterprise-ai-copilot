import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import (
    Document,
    DocumentStatus,
)
from app.models.document_chunk import (
    DocumentChunk,
)


class DocumentRepository:

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:

        self.session = session

    async def create(
        self,
        document: Document,
    ) -> Document:

        try:

            self.session.add(document)

            await self.session.commit()

            await self.session.refresh(
                document
            )

            return document

        except Exception:

            await self.session.rollback()

            raise

    async def get_by_id(
        self,
        document_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> Document | None:

        result = await self.session.execute(
            select(Document).where(
                Document.id
                == document_id,
                Document.tenant_id
                == tenant_id,
            )
        )

        return result.scalar_one_or_none()

    async def get_by_checksum(
        self,
        tenant_id: uuid.UUID,
        checksum: str,
    ) -> Document | None:

        result = await self.session.execute(
            select(Document).where(
                Document.tenant_id
                == tenant_id,
                Document.checksum
                == checksum,
            )
        )

        return result.scalar_one_or_none()

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        offset: int,
        limit: int,
    ) -> list[Document]:

        result = await self.session.execute(
            select(Document)
            .where(
                Document.tenant_id
                == tenant_id
            )
            .order_by(
                Document.created_at.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return list(
            result.scalars().all()
        )

    async def update_status(
        self,
        document: Document,
        status: DocumentStatus,
        error_message: str | None = None,
    ) -> Document:

        document.status = status
        document.error_message = (
            error_message
        )

        await self.session.commit()

        await self.session.refresh(
            document
        )

        return document

    async def delete_document(
        self,
        document_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> Document | None:
        """Delete a document and all indexed chunks for its tenant."""
        try:
            result = await self.session.execute(
                select(Document).where(
                    Document.id == document_id,
                    Document.tenant_id == tenant_id,
                )
            )

            document = result.scalar_one_or_none()

            if document is None:
                return None

            # document_chunks has no ON DELETE CASCADE, so remove
            # embeddings/chunks before deleting the parent document.
            await self.session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == document_id,
                    DocumentChunk.tenant_id == tenant_id,
                )
            )

            await self.session.execute(
                delete(Document).where(
                    Document.id == document_id,
                    Document.tenant_id == tenant_id,
                )
            )

            await self.session.commit()
            return document

        except Exception:
            await self.session.rollback()
            raise

    async def replace_chunks(
        self,
        document: Document,
        chunks: list[DocumentChunk],
    ) -> None:

        try:

            await self.session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id
                    == document.id,
                    DocumentChunk.tenant_id
                    == document.tenant_id,
                )
            )

            self.session.add_all(
                chunks
            )

            document.status = (
                DocumentStatus.INDEXED
            )

            document.error_message = None

            await self.session.commit()

            await self.session.refresh(
                document
            )

        except Exception:

            await self.session.rollback()

            raise