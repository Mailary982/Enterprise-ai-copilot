import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.gemini import (
    GeminiEmbeddingProvider,
)
from app.ingestion.chunking.text_chunker import (
    TextChunker,
)
from app.ingestion.normalizer import (
    normalize_text,
)
from app.ingestion.parsers.pdf import (
    PDFParser,
)
from app.ingestion.parsers.text import (
    TextParser,
)
from app.ingestion.storage.base import (
    ObjectStorage,
)
from app.models.document import (
    DocumentStatus,
)
from app.models.document_chunk import (
    DocumentChunk,
)
from app.repositories.document_repository import (
    DocumentRepository,
)


class IngestionService:

    def __init__(
        self,
        session: AsyncSession,
        storage: ObjectStorage,
    ) -> None:

        self.session = session

        self.repository = (
            DocumentRepository(
                session
            )
        )

        self.storage = storage

        self.embedding_provider = (
            GeminiEmbeddingProvider()
        )

        self.chunker = TextChunker(
            chunk_size=1000,
            overlap=150,
        )

    def _get_parser(
        self,
        content_type: str,
    ):
        if (
            content_type
            == "application/pdf"
        ):

            return PDFParser()

        if (
            content_type
            == "text/plain"
        ):

            return TextParser()

        raise ValueError(
            f"Unsupported content type: "
            f"{content_type}"
        )

    async def _build_chunks(
        self,
        document,
        data: bytes,
    ) -> list[DocumentChunk]:
        """
        Extract, normalize, chunk and embed the
        complete document before modifying the database.

        This ensures that expensive external operations
        complete before the chunk replacement transaction.
        """

        parser = self._get_parser(
            document.content_type
        )

        pages = await parser.parse(
            data
        )

        chunks: list[
            DocumentChunk
        ] = []

        global_chunk_index = 0

        for page in pages:

            normalized_text = (
                normalize_text(
                    page.text
                )
            )

            if not normalized_text:
                continue

            page_chunks = (
                self.chunker.chunk_page(
                    text=normalized_text,
                    page_number=(
                        page.page_number
                    ),
                )
            )

            for chunk in page_chunks:

                embedding = (
                    await self.embedding_provider.embed(
                        chunk.text
                    )
                )

                expected_dimension = (
                    self.embedding_provider.dimension
                )

                if len(embedding) != (
                    expected_dimension
                ):

                    raise ValueError(
                        "Embedding dimension "
                        f"mismatch: expected "
                        f"{expected_dimension}, "
                        f"got {len(embedding)}."
                    )

                chunks.append(
                    DocumentChunk(
                        id=uuid.uuid4(),

                        document_id=(
                            document.id
                        ),

                        tenant_id=(
                            document.tenant_id
                        ),

                        content=chunk.text,

                        chunk_metadata={
                            "document_name": (
                                document.name
                            ),
                            "page_number": (
                                chunk.page_number
                            ),
                            "document_version": (
                                document.version
                            ),
                            "source": (
                                document.name
                            ),
                        },

                        chunk_index=(
                            global_chunk_index
                        ),

                        embedding=embedding,
                    )
                )

                global_chunk_index += 1

        if not chunks:

            raise ValueError(
                "Document contains no "
                "extractable text."
            )

        return chunks

    async def process(
        self,
        document_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> None:

        document = (
            await self.repository.get_by_id(
                document_id=document_id,
                tenant_id=tenant_id,
            )
        )

        if document is None:

            raise ValueError(
                "Document not found."
            )

        if (
            document.status
            == DocumentStatus.ARCHIVED
        ):

            raise ValueError(
                "Archived documents cannot "
                "be processed."
            )

        await self.repository.update_status(
            document=document,
            status=DocumentStatus.PROCESSING,
            error_message=None,
        )

        try:

            data = await self.storage.read(
                document.storage_uri
            )

            chunks = (
                await self._build_chunks(
                    document=document,
                    data=data,
                )
            )

            await self.repository.replace_chunks(
                document=document,
                chunks=chunks,
            )

        except Exception as exc:

            await self.repository.update_status(
                document=document,
                status=DocumentStatus.FAILED,
                error_message=str(exc),
            )

            raise

    async def retry(
        self,
        document_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> None:

        document = (
            await self.repository.get_by_id(
                document_id=document_id,
                tenant_id=tenant_id,
            )
        )

        if document is None:

            raise ValueError(
                "Document not found."
            )

        if (
            document.status
            != DocumentStatus.FAILED
        ):

            raise ValueError(
                "Only failed documents "
                "can be retried."
            )

        await self.process(
            document_id=document_id,
            tenant_id=tenant_id,
        )