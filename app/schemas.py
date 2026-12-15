"""Pydantic request/response models shared across API routes."""
import datetime

from pydantic import BaseModel, EmailStr, Field


# ---- Auth ----
class RegisterRequest(BaseModel):
    email: EmailStr


class RegisterResponse(BaseModel):
    email: EmailStr
    api_key: str = Field(description="Shown only once. Store it securely.")


# ---- Documents ----
class DocumentResponse(BaseModel):
    id: int
    filename: str
    num_chunks: int
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]


class DocumentDeleteResponse(BaseModel):
    id: int
    deleted: bool


# ---- Query ----
class QueryRequest(BaseModel):
    document_id: int
    question: str = Field(min_length=1, max_length=2000)


class SourceChunk(BaseModel):
    chunk_index: int
    page: int | None = None
    text: str


class QueryResponse(BaseModel):
    document_id: int
    question: str
    answer: str
    sources: list[SourceChunk]
    latency_ms: float


# ---- Misc ----
class HealthResponse(BaseModel):
    status: str
    mode: str = "live"
    embedding_model: str | None = None
    llm_model: str | None = None
    chunk_size: int | None = None
    chunk_overlap: int | None = None
    retrieval_k: int | None = None
