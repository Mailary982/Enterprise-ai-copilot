import uuid

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):

    tenant_id: uuid.UUID

    question: str = Field(
        min_length=1,
        max_length=5000,
    )


class CitationResponse(BaseModel):

    document_id: uuid.UUID

    document_name: str

    chunk_id: uuid.UUID

    page_number: int | None

    similarity_score: float = Field(
        ge=0.0,
        le=1.0,
    )


class ChatResponse(BaseModel):

    answer: str

    citations: list[CitationResponse]