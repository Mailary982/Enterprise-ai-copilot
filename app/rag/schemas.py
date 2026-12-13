import uuid

from pydantic import BaseModel, Field


class RetrievedEvidence(BaseModel):
    chunk_id: uuid.UUID

    document_id: uuid.UUID

    document_name: str

    page_number: int | None

    chunk_index: int

    content: str

    vector_distance: float | None = Field(
        default=None,
        ge=0.0,
    )

    lexical_score: float | None = Field(
        default=None,
        ge=0.0,
    )

    rrf_score: float = Field(
        ge=0.0,
    )

    rerank_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class Citation(BaseModel):
    document_id: uuid.UUID

    document_name: str

    chunk_id: uuid.UUID

    page_number: int | None

    vector_distance: float | None = Field(
        default=None,
        ge=0.0,
    )

    lexical_score: float | None = Field(
        default=None,
        ge=0.0,
    )

    rrf_score: float = Field(
        ge=0.0,
    )

    rerank_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class ChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000,
    )


class ChatResponse(BaseModel):
    answer: str

    citations: list[Citation]
