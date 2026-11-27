# Architecture

```mermaid
flowchart LR
  subgraph Browser
    M["Salesman phone view<br/>(offline outbox)"]
    D["Desktop screens<br/>admin · production · auditor · owner"]
  end
  subgraph FastAPI["FastAPI (backend/app)"]
    R["Routers (api/)<br/>JWT auth + role checks"]
    S["Services (services/)<br/>units · inventory · purchasing · production<br/>sales · receivables · costing · reports · alerts · analytics"]
    X["Exports<br/>CSV · Excel · PDF · invoice PDF"]
  end
  DB[("SQLite / PostgreSQL<br/>stock_movements ledger<br/>documents · audit_logs")]
  M -- "JSON /api" --> R
  D -- "JSON /api" --> R
  R --> S --> DB
  R --> X
  S -. "audit()" .-> DB
```

* **One deployable.** FastAPI serves both `/api/*` and the built React app (`frontend/dist`), so one process
  (or one container) runs everything. In development, Vite serves the UI on :5173 and proxies `/api`.
* **Business logic lives only in `services/`.** Routers validate input (Pydantic), check the role and
  commit; screens only display what the API returns. Every dashboard figure, alert and report is computed
  from the database on request; none is hard-coded.
* **Transactions.** Each write request runs in one SQLAlchemy session: for example completing a run issues
  materials, creates the batch, posts output and writes the audit entry together, or not at all.
* **Exact arithmetic.** `Decimal` end to end, serialised to JSON as strings ("187.50"); the UI only formats them.
* **Security.** PBKDF2-SHA256 password hashes, signed JWT bearer tokens (12 h), role checks on every
  endpoint, HMAC-signed links for sharing a single invoice PDF without a login, and the demo reset is
  refused unless the server runs with `FACTORYFLOW_DEMO=1` and the database is flagged as demo.

## Modules

| Module | Backend | Screens |
|---|---|---|
| Auth & roles | `security.py`, `api/auth.py` | Sign-in, role-based menu and route guards |
| Masters | `api/masters.py` | Masters (items, customers, suppliers), BOM |
| Inventory | `services/inventory.py`, `services/units.py` | Stock summary, stock ledger, adjustments |
| Purchasing | `services/purchasing.py` | Purchases |
| Production | `services/production.py` | Production runs (start, complete, reverse), overheads |
| Sales | `services/sales.py` | Mobile order, orders, invoices, dispatch, credit notes |
| Receivables | `services/receivables.py` | Payments & dues, ageing, statements |
| Costing | `services/costing.py` | Run cost build-up, cost per packet |
| Reports | `services/reports.py`, `services/exports.py` | Reports & exports |
| Alerts & analytics | `services/alerts.py`, `services/analytics.py` | Alert centre, owner dashboard |
| Demo | `benchmark.py`, `seed.py`, `cli.py` | Guided demo (steps, live checks, reset) |
