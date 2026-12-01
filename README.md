# ResolveIQ – AI-Powered IT Incident Triage and Resolution Assistant

ResolveIQ is an AI-powered IT incident management application that helps support teams classify technical issues, retrieve relevant troubleshooting documentation, and generate evidence-based resolution recommendations.

It combines Large Language Models (LLMs), Retrieval-Augmented Generation (RAG), LangChain and LangGraph to automate parts of the IT incident investigation workflow while maintaining human oversight for sensitive and high-risk incidents.

## Key Features

- **AI Incident Classification:** Categorizes incidents based on issue descriptions and estimates priority and affected scope.
- **Retrieval-Augmented Generation (RAG):** Retrieves relevant troubleshooting instructions from uploaded IT documentation.
- **Semantic Search:** Uses text embeddings and ChromaDB to identify relevant knowledge-base content.
- **AI-Powered Recommendations:** Generates troubleshooting steps grounded in retrieved documentation.
- **LangGraph Orchestration:** Coordinates incident classification, knowledge retrieval and conditional routing.
- **Human-in-the-Loop Routing:** Escalates unsupported, security-related, high-priority and uncertain incidents for human review.
- **Incident Management:** Stores incident descriptions, classifications, recommendations, sources and statuses in SQLite.
- **Similar Resolved Incidents:** Uses a dedicated ChromaDB collection to retrieve up to three semantically similar, human-recorded historical cases.
- **Resolution Feedback:** Requires a human-entered resolution note before an incident can be marked resolved; saved notes become searchable historical knowledge.
- **FAQ Knowledge Center:** Provides a searchable catalog of common IT questions, category filters and helpful/not-helpful feedback.
- **Analytics Dashboard:** Visualizes incident priority, category, status and daily activity.
- **REST APIs:** Provides endpoints for document uploads, incident triage, history retrieval and status management.

## System Architecture

```text
             IT Support Engineer
                      |
                      v
              ResolveIQ Dashboard
                      |
                      v
                 FastAPI
                      |
                      v
             LangGraph Workflow
                      |
          +-----------+-----------+
          |                       |
          v                       v
    Incident Classifier      RAG Pipeline
       (Ollama)                   |
                           Document Retrieval
                                  |
                            ChromaDB
                                  |
                           Retrieved Context
                                  |
                                  v
                            Local LLM
                                  |
                            Recommendation
                                  |
                                  v
                        Conditional Routing
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v
               Recommendation              Human Review
                    |                           |
                    +-------------+-------------+
                                  |
                                  v
                            SQLite Database
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v
             Verified Resolution           FAQ Knowledge
                    |                       Center (JSON)
                    v                           |
          Resolved-Incident Chroma             v
           Similarity Collection        Feedback in SQLite
                    |
                    v
          Similar Cases in Incident View
```

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend | FastAPI |
| LLM Integration | Ollama |
| Chat Model | Qwen 2.5 3B |
| Embedding Model | Nomic Embed Text |
| AI Framework | LangChain |
| Workflow Orchestration | LangGraph |
| Vector Database | ChromaDB |
| Relational Database | SQLite |
| Document Processing | PyPDF, LangChain Text Splitters |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## Application Workflow

### 1. Document Ingestion

IT troubleshooting documents are uploaded through the FastAPI application.

The document processing pipeline:

1. Extracts text from supported documents.
2. Splits text into smaller chunks.
3. Preserves source metadata.
4. Generates embeddings using the local embedding model.
5. Stores vectors and document metadata in ChromaDB.

### 2. Incident Classification

When an incident is submitted, the local LLM identifies:

- Incident category.
- Priority.
- Affected scope.
- Whether human review is necessary.

Deterministic business rules enforce additional escalation conditions.

### 3. Knowledge Retrieval

The RAG system converts the incident query into an embedding and retrieves semantically relevant troubleshooting chunks from ChromaDB.

A configurable cosine-distance threshold filters weak retrieval results.

### 4. Grounded Response Generation

The retrieved information is provided to the local LLM, which generates troubleshooting recommendations with source references and relevant security precautions.

Unsupported questions are rejected when no retrieved chunks pass the relevance filter.

### 5. Conditional Incident Routing

LangGraph coordinates the workflow and routes incidents based on classification and evidence availability.

High-risk incidents, security incidents, multiple-user incidents and unsupported queries are sent for human review.

### 6. Similar Historical Incident Retrieval

When a new incident is triaged, ResolveIQ searches a separate ChromaDB collection for up to three similar resolved cases. Only records with a human-entered resolution note are eligible. Results must pass the configured cosine-distance cutoff and have the same classifier category as the new incident. The displayed score is a similarity measure, not a probability. The result includes the previous incident description, category, similarity distance and recorded resolution. A configurable cosine-distance cutoff filters weak matches.

### 7. Resolution Feedback

A support engineer must enter a resolution note of at least 10 characters before changing an incident to `resolved`. SQLite stores the note and verification flag. ResolveIQ then embeds the case into the historical-incident collection. If Ollama or ChromaDB is temporarily unavailable, the resolution remains saved in SQLite and is eligible for indexing retry during a later search.

### 8. FAQ Knowledge Center

The dashboard exposes a curated FAQ catalog from `data/faqs.json`. Users can search by phrase, filter by category and submit helpful/not-helpful feedback. Feedback totals are stored in SQLite.

### 9. Analytics and Management

The dashboard provides:

- Total incident statistics.
- Priority distribution.
- Category distribution.
- Status distribution.
- Daily incident activity.
- Incident history and filtering.
- Manual status updates.

## Project Structure

```text
ResolveIQ/
|
|-- app/
|   |-- main.py
|   |
|   |-- core/
|   |   |-- config.py
|   |
|   |-- models/
|   |   |-- schemas.py
|   |   |-- incident_schemas.py
|   |
|   |-- services/
|       |-- document_service.py
|       |-- vector_store.py
|       |-- rag_service.py
|       |-- workflow.py
|       |-- incident_store.py
|       |-- faq_service.py
|       |-- similar_incident_service.py
|
|-- frontend/
|   |-- index.html
|   |-- static/
|       |-- style.css
|       |-- app.js
|
|-- data/
|   |-- sample_docs/
|   |-- faqs.json
|   |-- chroma/                 # Generated locally; not committed
|   |-- resolveiq.db            # Generated locally; not committed
|
|-- tests/
|   |-- conftest.py
|   |-- test_api.py
|   |-- test_incident_store.py
|   |-- test_faq_service.py
|   |-- test_similar_incident_service.py
|   |-- test_rag_service.py
|   |-- test_workflow.py
|
|-- screenshots/
|   |-- dashboard.png
|
|-- requirements.txt
|-- requirements-dev.txt
|-- .env.example
|-- .gitignore
```

## Installation and Setup

### Prerequisites

- Python 3.12
- Ollama
- Git
- VS Code (recommended)

### 1. Clone the repository

```bash
git clone https://github.com/sathwik2006-i/ResolveIq.git
cd ResolveIq
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 4. Download local models

```bash
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

### 5. Configure environment variables

Create a `.env` file using `.env.example`:

```env
OLLAMA_BASE_URL=http://localhost:11434

OLLAMA_LLM_MODEL=qwen2.5:3b

OLLAMA_EMBED_MODEL=nomic-embed-text

CHROMA_COLLECTION=resolveiq_incidents

MAX_RETRIEVAL_DISTANCE=0.30
MAX_SIMILAR_INCIDENT_DISTANCE=0.25
```

### 6. Start the application

```bash
uvicorn app.main:app --reload
```

### 7. Access ResolveIQ

Dashboard:

```text
http://127.0.0.1:8000/dashboard
```

Swagger API documentation:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application health |
| POST | `/api/v1/documents/upload` | Upload knowledge documents |
| POST | `/api/v1/ask` | Ask questions using RAG |
| POST | `/api/v1/incidents/triage` | Classify and process incidents |
| GET | `/api/v1/incidents` | Retrieve incident history |
| GET | `/api/v1/incidents/{incident_id}` | Retrieve individual incident |
| PATCH | `/api/v1/incidents/{incident_id}/status` | Update incident status; requires a resolution note when marking resolved |
| GET | `/api/v1/faqs` | Search and filter FAQ entries |
| GET | `/api/v1/faqs/{faq_id}` | Retrieve one FAQ |
| POST | `/api/v1/faqs/{faq_id}/feedback` | Record helpful/not-helpful feedback |
| GET | `/api/v1/analytics/summary` | Retrieve aggregate analytics |

## Running Automated Tests

The project uses pytest for automated testing.

Run the complete test suite:

```bash
python -m pytest -v
```

The automated test suite covers:

- API functionality and validation, including FAQ feedback and resolution-note requirements.
- Incident database operations and SQLite schema migration fields.
- FAQ search and helpfulness feedback persistence.
- Similar-incident retrieval filtering.
- RAG retrieval and fallback behaviour.
- LangGraph routing and classification.

LLM and vector database interactions are mocked in the automated tests; local Ollama/Chroma integration should also be checked manually.

## Current Limitations

- Local deployment using Ollama.
- Classification depends on LLM-generated predictions.
- Retrieval relevance thresholds for both document RAG and similar incidents require calibration against a larger evaluation dataset.
- Similar-incident search starts learning from human-recorded resolutions captured after this feature is enabled; older incident records without resolution notes are not treated as historical examples.
- FAQ content is curated in a local JSON catalog; editing the catalog is currently a developer task.
- FAQ helpfulness feedback is anonymous and does not enforce one vote per user.
- The `resolution_verified` flag means a human-entered resolution note was saved; user identity and approval are not authenticated because the current incident status API has no authentication or role-based authorization.
- Human escalation is represented as an incident status; full human approval and workflow resumption are not yet implemented.
- The application recommends troubleshooting actions but does not autonomously repair production systems.

## Future Improvements

- Authentication and role-based access control.
- Advanced retrieval techniques and reranking.
- FAQ administration and import of legacy ITSM knowledge.
- Integration with enterprise IT service-management platforms.
- Production deployment and monitoring.

## Project Objective

ResolveIQ demonstrates how LLMs, RAG and agentic workflow orchestration can be combined to build an enterprise-oriented IT support application that improves knowledge retrieval, incident triage and troubleshooting assistance while retaining human oversight.