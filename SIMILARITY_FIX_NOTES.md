# ResolveIQ similarity-search fix

This patch addresses the manual test where an offline-printer incident displayed an unrelated VPN-access incident as a 73% match.

## Changes

- Similar resolved incidents must have the same classifier category as the new incident when a category is available.
- The default maximum Chroma cosine distance is reduced from 0.45 to 0.25. Lower distance means a closer vector match.
- The dashboard now labels the percentage as **cosine similarity**, not a guaranteed match or probability.
- Two regression tests cover cross-category filtering and the stricter distance cutoff.

## Apply

Extract this patch into the root of the existing `resolveiq_day1` project and replace the listed source files. Keep `.env`, `.venv`, SQLite files, and ChromaDB data.

If your local `.env` contains `MAX_SIMILAR_INCIDENT_DISTANCE=0.45`, change it to:

```env
MAX_SIMILAR_INCIDENT_DISTANCE=0.25
```

If the setting is absent from `.env`, the new default is 0.25.

Restart Uvicorn after applying, then run:

```powershell
python -m pytest -v
```

The two added regression tests should bring the suite from 39 to 41 passing tests.
