# ResolveIQ deterministic priority-classification fix

This patch addresses the manual test where an isolated, non-critical office-printer issue was classified as Medium instead of Low.

## What changed

- Added a deterministic rule in `app/services/workflow.py` that changes **Medium -> Low only** when the incident is categorized as Hardware, affects exactly one user, and names an ordinary peripheral.
- Preserves High and Critical priorities.
- Does not downgrade shared or unknown-scope issues.
- Does not downgrade incidents that mention production, manufacturing, warehouse/shipping operations, payment/POS equipment, medical or patient-care equipment, safety/security systems, mission/business-critical equipment, sole/shared/department printers, or wider business impact.
- Updated the classifier prompt so the model understands when ordinary peripheral issues are normally Low and when business-critical equipment must not be downgraded.
- Added four regression tests for the expected low-priority printer case, high-priority preservation, business-critical equipment, and multiple-user peripheral issues.

## Apply

Extract this patch into the root of your existing `resolveiq_day1` folder and choose **Replace files**. It only replaces:

- `app/services/workflow.py`
- `tests/test_workflow.py`

It does not touch `.env`, `.venv`, SQLite, ChromaDB, or user data.

## Verify

Run:

```powershell
python -m pytest -v
```

Then restart:

```powershell
uvicorn app.main:app --reload
```

Submit the single-user office-printer example. Expected category: Hardware; priority: Low. A production/sole/shared printer or multiple-user incident should not be automatically downgraded.
