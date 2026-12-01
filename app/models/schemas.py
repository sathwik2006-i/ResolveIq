"""API schemas used by the ResolveIQ endpoints."""
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=1500)
    top_k: int = Field(default=4, ge=1, le=8)


class SourceReference(BaseModel):
    source: str
    page: int | None = None
    chunk_id: int | None = None
    distance: float
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
    used_context: bool


class UploadResponse(BaseModel):
    filename: str
    chunks_indexed: int
    message: str
