"""Semantic retrieval over human-recorded resolved incidents."""

import logging
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_core.documents import Document

from app.core.config import CHROMA_DIR, MAX_SIMILAR_INCIDENT_DISTANCE
from app.services.vector_store import get_embeddings
from app.services.incident_store import (
    list_verified_resolutions,
    mark_incident_similarity_indexed,
)

logger = logging.getLogger(__name__)

RESOLVED_COLLECTION = "resolveiq_resolved_incidents"


@lru_cache(maxsize=1)
def get_resolved_incident_store() -> Chroma:
    """Open a Chroma collection separate from the runbook document collection."""
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=RESOLVED_COLLECTION,
        embedding_function=get_embeddings(),
        persist_directory=str(CHROMA_DIR),
        collection_metadata={"hnsw:space": "cosine"},
    )


def index_resolved_incident(incident: dict) -> bool:
    """Index only incidents that contain an engineer-entered resolution note."""
    incident_id = str(incident.get("incident_id", "")).strip()
    description = str(incident.get("description", "")).strip()
    resolution_note = str(incident.get("resolution_note", "")).strip()

    if not incident_id or not description or len(resolution_note) < 10:
        raise ValueError("A verified incident description and resolution are required.")
    if not incident.get("resolution_verified", False):
        raise ValueError("Only human-recorded resolutions can be indexed.")
    if incident.get("status") not in {"resolved", "closed"}:
        raise ValueError("Only resolved or closed incidents can be indexed.")

    page_content = (
        f"Incident description: {description}\n"
        f"Category: {incident.get('category', 'other')}\n"
        f"Priority: {incident.get('priority', 'unknown')}\n"
        f"Verified resolution: {resolution_note}"
    )
    document = Document(
        page_content=page_content,
        metadata={
            "incident_id": incident_id,
            "description": description,
            "category": str(incident.get("category", "other")),
            "priority": str(incident.get("priority", "unknown")),
            "affected_scope": str(incident.get("affected_scope", "unknown")),
            "resolution_note": resolution_note,
            "resolved_at": str(incident.get("resolved_at", "")),
            "resolution_verified": True,
            "status": str(incident.get("status", "resolved")),
        },
    )

    # Chroma's upsert behavior makes re-indexing the same incident ID safe.
    get_resolved_incident_store().add_documents(
        documents=[document],
        ids=[incident_id],
    )
    mark_incident_similarity_indexed(incident_id)
    return True


def _ensure_verified_records_are_indexed() -> int:
    """Retry indexing records whose SQLite save succeeded but Chroma indexing did not."""
    records = list_verified_resolutions(only_unindexed=True)
    indexed = 0
    for record in records:
        try:
            index_resolved_incident(record)
            indexed += 1
        except Exception:
            logger.exception(
                "Could not index verified resolution for %s",
                record.get("incident_id"),
            )
    return indexed


def find_similar_resolved_incidents(
    question: str,
    category: str | None = None,
    top_k: int = 3,
    exclude_incident_id: str | None = None,
) -> list[dict]:
    """Return high-confidence historical matches with their verified resolutions."""
    if not isinstance(question, str) or len(question.strip()) < 5:
        raise ValueError("A question of at least 5 characters is required.")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
        raise ValueError("top_k must be an integer between 1 and 10.")

    # Avoid requiring an embedding-model call when there are no verified cases yet.
    verified_records = list_verified_resolutions()
    if not verified_records:
        return []
    eligible_ids = {
        str(record.get("incident_id", "")) for record in verified_records
    }

    _ensure_verified_records_are_indexed()

    query = question.strip()
    if category:
        query = f"Category: {category}\nIncident description: {query}"

    matches = get_resolved_incident_store().similarity_search_with_score(
        query,
        k=min(max(top_k + 2, top_k), 10),
    )

    results = []
    seen_ids: set[str] = set()
    for document, distance in matches:
        metadata = document.metadata or {}
        incident_id = str(metadata.get("incident_id", ""))
        if (
            not incident_id
            or incident_id == exclude_incident_id
            or incident_id in seen_ids
            or incident_id not in eligible_ids
        ):
            continue
        if not metadata.get("resolution_verified", False):
            continue

        # Similar incidents must belong to the same classifier category.
        # Vector similarity alone can connect unrelated domains through generic
        # words such as "employee", "unable", "system", or "issue".
        candidate_category = str(metadata.get("category", "other")).strip().lower()
        requested_category = str(category or "").strip().lower()
        if requested_category and candidate_category != requested_category:
            continue

        try:
            numeric_distance = float(distance)
        except (TypeError, ValueError):
            continue
        if numeric_distance < 0 or numeric_distance > MAX_SIMILAR_INCIDENT_DISTANCE:
            continue

        seen_ids.add(incident_id)
        results.append({
            "incident_id": incident_id,
            "description": str(metadata.get("description", "")),
            "category": str(metadata.get("category", "other")),
            "priority": str(metadata.get("priority", "unknown")),
            "affected_scope": str(metadata.get("affected_scope", "unknown")),
            "resolution_note": str(metadata.get("resolution_note", "")),
            "resolved_at": str(metadata.get("resolved_at", "")),
            "distance": round(numeric_distance, 4),
            "similarity": round(max(0.0, min(1.0, 1.0 - numeric_distance)), 4),
            "status": "resolved",
            "resolution_verified": True,
        })
        if len(results) >= top_k:
            break

    return results
