# ResolveIQ deterministic hardware-classification fix

This patch addresses the manual test where a single employee's offline printer was classified as `Network` instead of `Hardware`.

## What changed

- Added a deterministic rule in `app/services/workflow.py`: when the model returns `network` for a physical peripheral issue (for example, a printer or scanner), ResolveIQ changes the category to `hardware` unless the description also identifies a clear shared-network or network-infrastructure failure.
- Added classification guidance to the Ollama prompt so the model distinguishes physical device faults from infrastructure faults.
- Preserved genuine network incidents. Examples mentioning a failed router, switch, DNS, DHCP, gateway, firewall, network outage, or multiple devices affected remain `Network`.
- Added the deterministic override explanation to the incident's classification reason.
- Added two regression tests: one for a local offline printer and one confirming that a router/shared-network outage remains `Network`.

## Apply

Extract this patch into the root of your existing `resolveiq_day1` folder and choose **Replace files**. It only replaces:

- `app/services/workflow.py`
- `tests/test_workflow.py`

It does not touch `.env`, `.venv`, SQLite, ChromaDB, or any other application data.

## Verify

Run in your existing Windows virtual environment:

```powershell
python -m pytest -v
```

With both the enhanced-project and similarity-search patches applied, the current test files should collect **43 tests**. This patch adds two classification regression tests to the version that already contains the two similarity-search regression tests.

Then restart the app:

```powershell
uvicorn app.main:app --reload
```

Submit the single-printer incident again. Expected category: `Hardware`. Submit a separate incident describing a down router and multiple devices losing connectivity. Expected category: `Network`.
