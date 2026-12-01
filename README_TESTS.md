# ResolveIQ automated tests

The test suite checks the application without requiring a live Ollama model or modifying the developer's normal SQLite database.

## Install test dependencies

Activate the project's virtual environment, then run:

```powershell
python -m pip install -r requirements-dev.txt
```

## Run all tests

Stop the Uvicorn development server first, then run:

```powershell
python -m pytest -v
```

Run individual groups:

```powershell
python -m pytest tests/test_incident_store.py -v
python -m pytest tests/test_faq_service.py -v
python -m pytest tests/test_similar_incident_service.py -v
python -m pytest tests/test_workflow.py -v
python -m pytest tests/test_rag_service.py -v
python -m pytest tests/test_api.py -v
```

## Coverage

- Incident API validation, creation, status changes and analytics.
- SQLite persistence, backward-compatible schema migration, and verified-resolution storage.
- FAQ catalog search, category filtering and helpfulness feedback.
- Similar historical incident retrieval, distance filtering and verified-record requirements.
- RAG relevance filtering and fallback behavior.
- LangGraph classification and human-review routing.
- Dashboard and static-asset delivery.

The tests use temporary SQLite databases and mock the model/vector-store calls where applicable. Also perform one local integration check with Ollama and ChromaDB after the automated tests pass.
