# Project status

_Last updated: 27 Nov 2026_

## Done

* Backend (FastAPI + SQLAlchemy): ledger-based inventory with moving weighted-average valuation, unit
  conversion, purchases, versioned BOMs, two-step production runs with variance flags and WIP, finished-goods
  batches with expiry and FEFO dispatch, orders with stock check and reservation, GST invoices (CGST/SGST or
  IGST, FY numbering), invoice PDF and signed share link, credit notes, payments with allocation and ageing,
  costing with overhead rules, 13 auditor reports with CSV/Excel/PDF export, deterministic alerts, owner
  dashboard analytics, audit trail, guided demo with live benchmark checks and guarded reset.
* Frontend (React + TypeScript + Vite + Tailwind): role-based navigation for 5 roles, mobile order entry with
  offline outbox and idempotent sync, every screen listed in `docs/REQUIREMENTS_TRACEABILITY.md`.
* Tests: backend pytest suite (units, GST maths, benchmark, ledger integrity, roles, exports, audit) and a
  Playwright end-to-end test that runs the whole benchmark in a real browser. See `docs/TEST_REPORT.md`.
* Demo video pipeline (Playwright recording + macOS TTS narration + FFmpeg), validated by FFprobe.
* Documentation: README, design note, traceability matrix, architecture, API, benchmark walkthrough,
  video README, test report.

## Not verified in this environment

* `docker compose up` (Docker is not installed here). The Dockerfile and compose file are written but untested.
* PostgreSQL: see `docs/TEST_REPORT.md` for whether the suite was run against PostgreSQL.
* Windows scripts (`start.ps1`, `scripts/render_demo_video.ps1`, the System.Speech narration path) were
  written for Windows but only the macOS path was executed.

## Next actions

1. Set your git identity, create the GitHub repository and push (instructions at the end of the README).
2. Upload `demo/FactoryFlow_Demo.mp4` as an unlisted YouTube or Drive video and add the link to the README.
3. Optionally deploy (for example a small VM with `docker compose up -d`) and add the live link.
4. Before the interview: rehearse explaining `services/inventory.py` (weighted average and ledger),
   `services/production.py` (start/complete, variance), `services/sales.py` (GST split) and `services/costing.py`.

## Useful commands

```bash
cd backend && ../.venv/bin/python -m app.cli reset --benchmark      # rebuild DB and run the benchmark
../.venv/bin/python -m pytest -q                                     # backend tests (from backend/)
cd .. && .venv/bin/python -m pytest tests/e2e -q                     # browser test (app must be running)
.venv/bin/python scripts/record_demo.py                              # record the video (app must be running)
.venv/bin/python scripts/record_demo.py --resume                     # continue an interrupted recording
```
