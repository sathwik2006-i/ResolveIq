"""Request models for incident intake and status management."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IncidentTriageRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    question: str = Field(
        min_length=5,
        max_length=5000,
        description="Description of the IT incident",
    )
    top_k: int = Field(default=4, ge=1, le=10)


class IncidentStatusUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    status: Literal[
        "awaiting_human_review",
        "recommendation_ready",
        "in_progress",
        "resolved",
        "closed",
    ]
    resolution_note: str | None = Field(
        default=None,
        min_length=10,
        max_length=3000,
        description="Human-entered resolution required when status is resolved",
    )


class FAQFeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    helpful: bool
