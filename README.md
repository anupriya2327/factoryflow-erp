# FactoryFlow

**Integrated Order-to-Audit Management System** for a small food manufacturer: one system that takes a
snack factory from the salesman's order to the auditor's monthly report. Every transaction is entered once,
at its source, and flows into stock, production, costing and accounts.

![Owner dashboard](screenshots/01-owner-dashboard.jpg)

* Demo video (real recording of this app, section 5 benchmark in order): VIDEO LINK HERE (unlisted YouTube / Drive; the file is kept out of git because of its size)
  (upload as an unlisted YouTube / Drive link for submission)
* Design note (data model, stock and BOM logic, costing): [`docs/DESIGN_NOTE.md`](docs/DESIGN_NOTE.md)
* Requirements traceability matrix: [`docs/REQUIREMENTS_TRACEABILITY.md`](docs/REQUIREMENTS_TRACEABILITY.md)
* Architecture and API: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/API.md`](docs/API.md) (live OpenAPI docs at `/docs`)
* Benchmark walkthrough: [`docs/BENCHMARK.md`](docs/BENCHMARK.md) · Test report: [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md)
* Status and next actions: [`PROJECT_STATUS.md`](PROJECT_STATUS.md)

> Built as an individual submission for the internship shortlisting task of the Centre for Digital
> Infrastructure, NIT Tiruchirappalli. It is not developed or endorsed by NIT Trichy. The company, customers
> and figures are dummy data from section 5 of the problem statement or invented.

## Run it

**One command (macOS / Linux):** needs Python 3.12 and Node 18+.

```bash
./start.sh            # creates .venv, builds the React app, seeds the DB, serves http://localhost:8000
```

**Windows (PowerShell):** `.\start.ps1`. **Docker (app + PostgreSQL):** `docker compose up --build`, then open
http://localhost:8000.

**Manual / development:**

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd backend
../.venv/bin/python -m app.cli reset              # section 5 master data + last month's sample activity
../.venv/bin/uvicorn app.main:app --reload        # API on :8000 (also serves frontend/dist if built)
cd ../frontend && npm ci && npm run dev           # UI on :5173 with /api proxied to :8000
```

Rerun the benchmark yourself, from a clean database, without the UI:

```bash
cd backend && ../.venv/bin/python -m app.cli reset --benchmark   # runs all nine steps, prints 15 checks
```

### Test logins (also one-click buttons on the sign-in page in demo mode)

| Role | Username | Password | Sees |
|---|---|---|---|
| Owner | `owner` | `owner123` | Everything, dashboard, alerts, guided demo, reset |
| Factory admin | `admin` | `admin123` | Orders, invoices, dispatch, payments, masters |
| Salesman A | `salesman.a` | `sales123` | Mobile order entry for own customers (Retailer A) |
| Salesman B | `salesman.b` | `sales123` | Mobile order entry for own customers (Distributor B) |
| Production supervisor | `production` | `prod123` | Purchases, BOM, production runs, stock, overheads |
| Accountant / auditor | `auditor` | `audit123` | Read-only reports, ledgers, invoices, audit trail |

## Stack and why

**React + TypeScript + Vite + Tailwind** for one responsive web app: the salesman uses it as a phone-sized
page (no app-store install, works on any phone, keeps an offline outbox), and the admin and supervisor use the
desktop layout. **FastAPI + SQLAlchemy** keep all business rules in tested Python services with exact
`Decimal` arithmetic. **SQLite** makes the demo a single command; the same models run on **PostgreSQL**
(`DATABASE_URL`, Docker Compose). Tests use **Pytest** (services and API) and **Playwright** (real browser),
and Playwright plus **FFmpeg** also produce the demo video.

## What is built, against the section 6 tiers

| Tier | Item | Status |
|---|---|---|
| Must | Login with roles (5 roles, route- and API-level checks) | Done |
| Must | Product, customer, raw-material and BOM masters (BOM versions) | Done |
| Must | Mobile-friendly order entry and admin approval (edit qty/price, reject) | Done |
| Must | GST invoice as PDF (CGST/SGST or IGST, HSN, FY numbering, amount in words) | Done |
| Must | Production run updates raw-material and finished-goods stock automatically | Done (two steps: issue, then output) |
| Must | Planned vs actual consumption and yield, with variance | Done |
| Must | Stock summary and stock ledger | Done |
| Must | Sales register and stock report, Excel/CSV export (plus PDF) | Done |
| Should | Purchases and supplier records | Done |
| Should | Payments, outstanding and ageing | Done |
| Should | Cost per packet with overheads | Done |
| Should | GST summary report (GSTR-1 tables 4, 7, 9B, 12; GSTR-3B 3.1) | Done |
| Should | Variance alerts beyond a tolerance (configurable, default 3%) | Done |
| Should | Owner dashboard (month-on-month) | Done |
| Stretch | Offline order capture with sync (idempotent `client_uuid`) | Done |
| Stretch | Batch and expiry tracking, first-expiry-first-out dispatch | Done |
| Stretch | Reorder levels and low-stock alerts | Done |
| Stretch | Production planning from pending orders | Done (batches to make per product) |
| Stretch | Route/GPS log, Tally export, e-invoice format, Tamil UI | Not done |

Added on top of the brief: an **alert centre** (inventory, production and finance rules with severity and
suggested action), **batch traceability** (batch → run → materials → dispatches → customers), an **executive
dashboard** with documented formulas, and a **guided demo mode** that posts each benchmark step through the
real services and shows live pass/fail checks, with a reset that only works in demo mode and needs the word RESET.

## Benchmark results (section 5)

All values below come from the database after running the nine steps; they are asserted by
`backend/tests/test_benchmark.py`, `backend/tests/test_api.py` and the browser test, and shown live on the
*Guided demo* page.

| Check | Expected | FactoryFlow |
|---|---|---|
| Flour closing balance | 120 kg | **120 kg** |
| Oil closing balance | 19.5 L | **19.5 L** |
| Spice mix closing balance | (3.8 kg) | **3.8 kg** |
| Pouches closing balance | 306 | **306** (194 issued: 188 used + 6 damaged) |
| Cartons closing balance | (21) | **21** |
| Finished goods after run | 238 | **238** (50 opening + 188, new batch MUR200-YYYYMMDD-01) |
| Finished goods after Retailer A dispatch | 88 | **88** (FEFO: 50 from the opening batch, 100 from the new batch) |
| Yield variance | -6%, flagged | **-6.00%, flagged** |
| Oil consumption variance | +5%, flagged | **+5.00%, flagged (EXCESS)** |
| Retailer A invoice | ₹7,500 + ₹187.50 + ₹187.50 = ₹7,875 | **₹7,500.00 + ₹187.50 CGST + ₹187.50 SGST = ₹7,875** |
| Retailer A outstanding | ₹3,875 | **₹3,875.00** |
| Distributor B order | shortage 32, IGST if invoiced | **Shortage 32 packets, approval blocked; preview IGST ₹300 on ₹6,000; plan 1 batch** |
| Cost per packet | your figure + method | **₹31.14** = (₹4,055 materials + ₹1,800 overheads) / 188 good packets; margin ₹18.86 (37.71%) |

**Valuation method:** moving weighted average (flour issued at (100×42 + 60×45)/160 = ₹43.125/kg).
**Overhead rule:** run-specific labour/gas/power charged 100% to that run; monthly overheads without a run are
shared across that month's runs by good packets. Details in the design note. **There are no differences from
the expected figures.**

Two results depend on interpretation and are explained, not changed:
* **Cartons** show -10% (9 used vs 10 planned) and are marked UNDER. This is a consequence of the lower output
  (188 packets fill 9 cartons plus 8 loose); it is reported, not treated as excess consumption.
* **Pouches** show -3.00% (194 vs 200), within the 3% tolerance; the 6 damaged pouches are recorded separately
  and raise a packaging-wastage alert (6/194 = 3.09% > 3%).

## Assumptions

* Opening stock is dated the first day of the previous month; the benchmark transactions are dated today.
* Opening finished goods (50 packets of Murukku) are valued at **₹30.00/packet** (not given in the brief) and
  sit in an opening batch `MUR200-OPENING` that expires 90 days after the opening date.
* Murukku 200 g: HSN 21069099, GST 5% as instructed by the brief (the real rate may differ), 20 packets per
  carton, 90-day shelf life, reorder level 100 packets. Raw/packaging reorder levels are invented
  (flour 50 kg, oil 20 L, spice 2 kg, pouches 300, cartons 25), so oil (19.5 L) and cartons (21) raise
  low-stock alerts after the run.
* Flour purchase has 0% input GST (loose flour); purchase rates are ex-GST and are the cost basis.
* Retailer A: GSTIN 33…, Tamil Nadu (33), 30-day credit. Distributor B: GSTIN 29…, Karnataka (29), 45-day credit.
  The factory GSTIN and all GSTINs are dummy values.
* Invoices round the total to the rupee with an explicit round-off line (₹0.00 in the benchmark).
* An order whose stock is short is **not** auto-split. The admin either reduces the quantity (edit) or waits
  for production; the screen shows the shortage and the batches to make.
* "Last month's sample activity" (Mixture 200 g, its own materials and two other customers) is seeded only
  for month-on-month charts; it shares no item or customer with the benchmark. Use `reset --no-history` to skip it.

## Known gaps and limitations

* Overheads are not capitalised into the finished-goods ledger value (they drive cost per packet and margin).
* No partial dispatch, no customer-specific schemes/discounts UI (customer prices exist in the data model),
  no Tally/e-invoice export, no GPS visit log, no Tamil UI.
* Purchase GST is captured per line but there is no input-tax credit report or supplier payables.
* The offline outbox stores orders in the phone browser's localStorage; master data is cached for offline
  use but stock shown offline may be stale.
* PostgreSQL support uses the same SQLAlchemy models and `NUMERIC(18,4)` columns, and Docker Compose is
  provided, but in this build environment only SQLite was executed (no Docker or PostgreSQL available).
* JWT tokens are kept in localStorage (fine for a prototype; httpOnly cookies would be safer).
* The demo narration is synthetic speech (macOS `say`), not a human voice.

## Repository layout

```
backend/app/        FastAPI app: models.py, services/ (business rules), api/ (routers), seed.py, benchmark.py, cli.py
backend/tests/      pytest: units & GST maths, benchmark, ledger integrity, roles, exports, audit
frontend/src/       React app: pages/ per screen, components/ (layout, tables, report viewer)
tests/e2e/          Playwright browser test of the whole benchmark
scripts/            demo_flow.py (shared UI automation), record_demo.py, narration.py, render_demo_video.{ps1,sh}
demo/               FactoryFlow_Demo.mp4, video-script.md, VIDEO_README.md, video_validation.json
docs/               design note, traceability matrix, architecture, API, benchmark, test report, source/
```

## Tests

```bash
.venv/bin/python -m pytest backend/tests -q                 # services + API (fresh SQLite per test)
cd frontend && npm run build                                # TypeScript check + production build
# with the app running on :8000:
.venv/bin/python -m pytest tests/e2e -q                      # real browser, all benchmark scenes
```

Latest results are in [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md).

## Publishing

The repository is prepared but **not pushed**. To publish: create an empty GitHub repository, then
`git remote add origin <url> && git push -u origin main`, upload `demo/FactoryFlow_Demo.mp4` to YouTube/Drive
(unlisted) and put both links in this README. Commits are authored as "FactoryFlow Developer"; set your own
name first with `git config user.name/user.email` and, if you want, rewrite the author on existing commits with
`git rebase -r --root --exec "git commit --amend --no-edit --reset-author"`.
