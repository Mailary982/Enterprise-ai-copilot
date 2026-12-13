import uuid
from dataclasses import dataclass

from app.models.document_chunk import DocumentChunk


@dataclass(frozen=True)
class RetrievalResult:

    chunk: DocumentChunk

    document_name: str

    rank: int

    source: str

    score: float