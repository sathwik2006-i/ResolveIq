# ResolveIQ v0.3.0 upgrade notes

This update adds three user-facing capabilities without replacing the existing incident workflow.

## What's new

1. **FAQ Knowledge Center** — ten curated IT support FAQs are loaded from `data/faqs.json`. The dashboard supports text search, category filtering, and helpful/not-helpful feedback. Feedback counts are stored in SQLite.
2. **Similar resolved incidents** — a new ChromaDB collection named `resolveiq_resolved_incidents` stores human-recorded resolutions separately from the runbook/document collection. New triage results can show up to three similar resolved cases when their cosine distance is within `MAX_SIMILAR_INCIDENT_DISTANCE`.
3. **Resolution feedback** — marking an incident as `resolved` now requires a resolution note of at least ten characters. The note is saved in SQLite and indexed for future similarity search. Reopened incidents are removed from verified-history eligibility.

## Database compatibility

The application adds columns to an existing SQLite `incidents` table using `ALTER TABLE` when the app starts. It also creates a `faq_feedback` table. Existing incident rows and the existing runbook collection are preserved.

The upgrade archive intentionally does not include `.env`, `.venv`, `data/resolveiq.db`, or generated ChromaDB files. Keep your own `.env` and local database when copying the new source files into your project.

## Suggested manual test

1. Start Ollama and make sure `qwen2.5:3b` and `nomic-embed-text` are available.
2. Start the app with `uvicorn app.main:app --reload` and open `/dashboard`.
3. Open **FAQ Knowledge Center**, search for `VPN`, and submit a helpful/not-helpful vote.
4. Submit a sample incident from the New Incident dialog.
5. Open that incident, change its status to **Resolved**, and enter a factual resolution note. Do not include secrets.
6. Submit another incident describing the same type of issue. The previous case should appear under **Similar Resolved Incidents** if its semantic distance is below the configured cutoff.
7. If resolution indexing is pending, verify that Ollama is running and try triaging another incident; unindexed saved resolutions are retried during search.

## Configuration

`MAX_SIMILAR_INCIDENT_DISTANCE` defaults to `0.25`. Lower values return fewer, closer matches. Historical results are also restricted to the same classifier category to prevent cross-domain matches such as a VPN case appearing for a printer issue. The displayed percentage is a cosine-similarity score, not a probability that the previous resolution will work.

## Current scope

The FAQ catalog is maintained in JSON by the project developer. Similar-incident search only learns from resolutions entered after this feature is enabled; historical cases without verified resolution notes are not automatically treated as solved examples. The application still does not authenticate users or enforce role-based access to incident updates.

The `resolution_verified` flag currently means that a resolution note was manually entered and saved. It is not cryptographic or identity-based proof of approval; authentication and role-based authorization remain future work.
