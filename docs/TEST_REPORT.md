# Test report

Run on 27 Nov 2026, macOS, Python 3.12, Node 24, SQLite.

| Suite | Command | Result |
|---|---|---|
| Backend services + API | `cd backend && ../.venv/bin/python -m pytest -q` | **28 passed** |
| Frontend type check + build | `cd frontend && npm run build` | **built, 0 TypeScript errors** |
| Browser end-to-end (13 scenes, all 9 benchmark steps, no console errors) | `.venv/bin/python -m pytest tests/e2e -q` | **13 passed** |
| Benchmark CLI from clean DB | `python -m app.cli reset --benchmark` | **15/15 checks pass** |
| Demo video validation (FFprobe + full decode) | `scripts/record_demo.py` | **5:42, 1920×1080, 30 fps, H.264 High + AAC stereo, 0 decode errors** |

Backend tests cover unit conversion (kg/g, L/ml, cartons), GST intra/inter-state split, half-up paisa
rounding and rupee round-off, no float drift over 1,000 lines, FY numbering, every section 5 figure step by
step, FEFO dispatch, ledger identity and balance = sum of movements, no negative stock, source document on
every movement, reservation of approved stock, credit-note cancellation with stock return and GST offset, run
reversal, idempotent offline re-sync, salesman/customer restriction, role permissions on the API, audit
before/after on edits, demo reset guard, report exports (xlsx, csv, pdf), invoice PDF and signed share link,
dashboard and alerts computed from data.

**Not run here:** PostgreSQL and Docker Compose (neither is installed in this environment), Windows scripts.
