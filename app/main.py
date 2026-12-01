
"""ResolveIQ FastAPI application."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import (
    FastAPI,
    File,
    HTTPException,
    UploadFile,
    Query,
)
from fastapi.responses import RedirectResponse

from app.core.config import (
    MAX_UPLOAD_MB,
    OLLAMA_BASE_URL,
    OLLAMA_EMBED_MODEL,
    OLLAMA_LLM_MODEL,
)

from app.models.schemas import (
    AskRequest,
    AskResponse,
    UploadResponse,
)

from app.models.incident_schemas import (
    IncidentTriageRequest,
    IncidentStatusUpdate,
    FAQFeedbackRequest,
)

from app.services.workflow import process_incident

from app.services.document_service import extract_and_split

from app.services.rag_service import answer_from_knowledge_base

from app.services.vector_store import get_vector_store

from app.services.incident_store import (
    initialize_database,
    create_incident,
    get_incident,
    list_incidents,
    update_incident_status,
    get_incident_analytics,
)
from app.services.faq_service import (
    get_faq,
    list_faqs,
    submit_faq_feedback,
)
from app.services.similar_incident_service import (
    find_similar_resolved_incidents,
    index_resolved_incident,
)
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
PROJECT_ROOT = Path(__file__).resolve().parents[1]

FRONTEND_DIR = PROJECT_ROOT / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"
DASHBOARD_FILE = FRONTEND_DIR / "index.html"

# ==================================================
# 1. LOGGING
# ==================================================

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


# ==================================================
# 2. VALID VALUES
# ==================================================

VALID_STATUSES = {
    "awaiting_human_review",
    "recommendation_ready",
    "in_progress",
    "resolved",
    "closed",
}

VALID_PRIORITIES = {
    "low",
    "medium",
    "high",
    "critical",
}

VALID_CATEGORIES = {
    "network",
    "database",
    "application",
    "access",
    "security",
    "hardware",
    "other",
}


# ==================================================
# 3. APPLICATION LIFESPAN
# ==================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Initialize application resources during startup.

    SQLite tables and indexes are created if they
    do not already exist.
    """

    logger.info("Starting ResolveIQ application...")

    initialize_database()

    logger.info("SQLite database initialized successfully.")

    yield

    logger.info("Shutting down ResolveIQ application.")


# ==================================================
# 4. FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="ResolveIQ API",
    description=(
        "AI-assisted IT incident triage, "
        "RAG-based knowledge retrieval and incident management."
    ),
    version="0.3.0",
    lifespan=lifespan,
)
app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static",
)
@app.get("/dashboard", include_in_schema=False)
def dashboard():
    """Serve the ResolveIQ incident management dashboard."""

    if not DASHBOARD_FILE.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dashboard file not found.",
        )

    return FileResponse(DASHBOARD_FILE)


# ==================================================
# 5. ROOT ENDPOINT
# ==================================================

@app.get("/", include_in_schema=False)
def root():
    """Redirect the browser to Swagger documentation."""

    return RedirectResponse(url="/docs")


# ==================================================
# 6. HEALTH CHECK
# ==================================================

@app.get("/health")
def health():
    """Return application and model configuration."""

    return {
        "status": "ok",
        "application": "ResolveIQ",
        "ollama_base_url": OLLAMA_BASE_URL,
        "llm_model": OLLAMA_LLM_MODEL,
        "embedding_model": OLLAMA_EMBED_MODEL,
        "database": "SQLite",
    }


# ==================================================
# 7. DOCUMENT UPLOAD
# ==================================================

@app.post(
    "/api/v1/documents/upload",
    response_model=UploadResponse,
)
async def upload_document(file: UploadFile = File(...)):
    """
    Upload and process PDF, TXT or Markdown documents.

    Processing:
    1. Read document.
    2. Extract text.
    3. Split into chunks.
    4. Generate embeddings.
    5. Store in ChromaDB.
    """

    filename = Path(
        file.filename or "uploaded_file"
    ).name

    file_bytes = await file.read()

    try:

        if not file_bytes:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty.",
            )

        max_bytes = MAX_UPLOAD_MB * 1024 * 1024

        if len(file_bytes) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"File too large. Maximum allowed size "
                    f"is {MAX_UPLOAD_MB} MB."
                ),
            )

        chunks = extract_and_split(
            filename,
            file_bytes,
        )

        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="No readable content found in the document.",
            )

        ids = [
            str(uuid4())
            for _ in chunks
        ]

        get_vector_store().add_documents(
            documents=chunks,
            ids=ids,
        )

        logger.info(
            "Indexed document %s with %d chunks.",
            filename,
            len(chunks),
        )

        return UploadResponse(
            filename=filename,
            chunks_indexed=len(chunks),
            message=(
                "Document processed, embedded "
                "and saved to Chroma."
            ),
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Document indexing failed.")

        raise HTTPException(
            status_code=503,
            detail=(
                "Document indexing failed. Check Ollama "
                f"and embedding model configuration. Details: {exc}"
            ),
        ) from exc

    finally:
        await file.close()


# ==================================================
# 8. BASIC RAG QUESTION ANSWERING
# ==================================================

@app.post(
    "/api/v1/ask",
    response_model=AskResponse,
)
def ask_question(request: AskRequest):
    """
    Retrieve relevant runbook chunks
    and generate an evidence-grounded answer.
    """

    try:

        answer, sources, used_context = (
            answer_from_knowledge_base(
                question=request.question,
                top_k=request.top_k,
            )
        )

        return AskResponse(
            answer=answer,
            sources=sources,
            used_context=used_context,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Question answering failed.")

        raise HTTPException(
            status_code=503,
            detail=(
                "Question answering failed. Check Ollama "
                f"and model configuration. Details: {exc}"
            ),
        ) from exc


# ==================================================
# 9. CREATE AND TRIAGE INCIDENT
# ==================================================

@app.post("/api/v1/incidents/triage")
def triage_incident(
    payload: IncidentTriageRequest,
):
    """
    Complete incident processing pipeline.

    1. Classify incident using LangGraph.
    2. Retrieve relevant troubleshooting information.
    3. Generate recommendation.
    4. Determine final routing status.
    5. Persist incident in SQLite.
    """

    try:

        # ------------------------------------------
        # STEP 1: Execute LangGraph workflow
        # ------------------------------------------

        result = process_incident(
            question=payload.question,
            top_k=payload.top_k,
        )

        # ------------------------------------------
        # STEP 2: Find similar, engineer-verified cases
        # ------------------------------------------

        try:
            result["similar_incidents"] = find_similar_resolved_incidents(
                question=payload.question,
                category=result.get("category"),
                top_k=3,
            )
        except Exception:
            # Historical search is an enhancement; it must not block triage.
            logger.exception("Similar incident retrieval failed; continuing without historical matches.")
            result["similar_incidents"] = []

        # ------------------------------------------
        # STEP 3: Save incident to SQLite
        # ------------------------------------------

        saved_incident = create_incident(
            description=payload.question,
            result=result,
        )

        logger.info(
            "Incident created: %s",
            saved_incident["incident_id"],
        )

        # ------------------------------------------
        # STEP 4: Return persisted incident
        # ------------------------------------------

        return saved_incident

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Incident processing or database storage failed."
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Incident processing failed. "
                "Check server logs."
            ),
        ) from exc


# ==================================================
# 10. LIST INCIDENTS
# ==================================================

@app.get("/api/v1/incidents")
def fetch_incidents(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """
    Retrieve incidents with optional filtering.

    Supported filters:
    - status
    - priority
    - category
    - limit
    - offset
    """

    # Validate filter values.

    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(
            status_code=422,
            detail="Invalid incident status.",
        )

    if priority is not None and priority not in VALID_PRIORITIES:
        raise HTTPException(
            status_code=422,
            detail="Invalid incident priority.",
        )

    if category is not None and category not in VALID_CATEGORIES:
        raise HTTPException(
            status_code=422,
            detail="Invalid incident category.",
        )

    try:

        incidents = list_incidents(
            status=status,
            priority=priority,
            category=category,
            limit=limit,
            offset=offset,
        )

        return {
            "count": len(incidents),
            "limit": limit,
            "offset": offset,
            "incidents": incidents,
        }

    except Exception as exc:
        logger.exception("Incident retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve incidents.",
        ) from exc


# ==================================================
# FAQ KNOWLEDGE CENTER
# ==================================================

@app.get("/api/v1/faqs")
def fetch_faqs(
    query: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None),
):
    """Search the curated FAQ catalog and include feedback totals."""
    if category is not None and category not in VALID_CATEGORIES:
        raise HTTPException(status_code=422, detail="Invalid FAQ category.")

    try:
        records = list_faqs(query=query, category=category)
        return {"count": len(records), "faqs": records}
    except Exception as exc:
        logger.exception("FAQ catalog retrieval failed.")
        raise HTTPException(status_code=500, detail="Failed to retrieve FAQs.") from exc


@app.get("/api/v1/faqs/{faq_id}")
def fetch_faq_details(faq_id: str):
    """Retrieve one FAQ entry."""
    try:
        record = get_faq(faq_id)
        if record is None:
            raise HTTPException(status_code=404, detail="FAQ not found.")
        return record
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("FAQ retrieval failed for %s.", faq_id)
        raise HTTPException(status_code=500, detail="Failed to retrieve FAQ.") from exc


@app.post("/api/v1/faqs/{faq_id}/feedback")
def submit_faq_vote(faq_id: str, payload: FAQFeedbackRequest):
    """Record whether an FAQ answer was helpful."""
    try:
        counts = submit_faq_feedback(faq_id, payload.helpful)
        return {"faq_id": faq_id, **counts}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("FAQ feedback could not be recorded.")
        raise HTTPException(status_code=500, detail="Failed to record FAQ feedback.") from exc


# ==================================================
# INCIDENT ANALYTICS API
# ==================================================

@app.get("/api/v1/analytics/summary")
def fetch_analytics(
    days: int = Query(default=7, ge=1, le=30),
):
    """Return aggregate analytics for the dashboard."""

    try:
        return get_incident_analytics(days=days)

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Analytics retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="Failed to generate incident analytics.",
        ) from exc


# ==================================================
# 11. GET INDIVIDUAL INCIDENT
# ==================================================

@app.get("/api/v1/incidents/{incident_id}")
def fetch_incident_details(
    incident_id: str,
):
    """Retrieve complete details of one incident."""

    try:

        incident = get_incident(
            incident_id=incident_id,
        )

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found.",
            )

        return incident

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception(
            "Could not retrieve incident %s.",
            incident_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve incident details.",
        ) from exc


# ==================================================
# 12. UPDATE INCIDENT STATUS
# ==================================================

@app.patch(
    "/api/v1/incidents/{incident_id}/status"
)
def change_incident_status(
    incident_id: str,
    payload: IncidentStatusUpdate,
):
    """
    Update the operational status of an incident.

    This endpoint supports manual incident tracking.
    """

    try:

        if payload.status == "resolved" and not payload.resolution_note:
            raise HTTPException(
                status_code=422,
                detail="A verified resolution note (at least 10 characters) is required before marking an incident resolved.",
            )

        updated_incident = update_incident_status(
            incident_id=incident_id,
            new_status=payload.status,
            resolution_note=payload.resolution_note,
        )

        if updated_incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found.",
            )

        if payload.status == "resolved":
            try:
                index_resolved_incident(updated_incident)
                updated_incident = get_incident(incident_id)
                logger.info("Verified resolution indexed for %s.", incident_id)
            except Exception:
                # The SQLite resolution is saved. Keep it pending so search can retry later.
                logger.exception("Resolution saved but Chroma indexing failed for %s.", incident_id)
                updated_incident = get_incident(incident_id)

        logger.info(
            "Incident %s updated to %s.",
            incident_id,
            payload.status,
        )

        return updated_incident

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Incident status update failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to update incident status.",
        ) from exc
