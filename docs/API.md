# API reference

Generated from the FastAPI OpenAPI schema (`python -c` snippet in PROJECT_STATUS.md). With the server running, the interactive version is at `/docs` and the raw schema at `/openapi.json`.

All endpoints except login, health, demo-users and the signed public invoice link need `Authorization: Bearer <token>` from `POST /api/auth/login`. Money and quantities are exact decimal strings.

## auth

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Me |
| GET | `/api/auth/demo-users` | Only in demo mode: the published test logins, so evaluators can sign in with one click. |

## masters

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/units` | Units |
| GET | `/api/items` | List Items |
| POST | `/api/items` | Create Item |
| PUT | `/api/items/{item_id}` | Update Item |
| GET | `/api/pricelist` | Finished products with price (customer-specific if any) and available stock, for order entry. |
| GET | `/api/customers` | Customers |
| POST | `/api/customers` | Create Customer |
| PUT | `/api/customers/{cid}` | Update Customer |
| GET | `/api/salesmen` | Salesmen |
| GET | `/api/suppliers` | Suppliers |
| POST | `/api/suppliers` | Create Supplier |
| GET | `/api/boms` | Boms |
| POST | `/api/boms` | Create Bom |
| GET | `/api/settings` | Settings |
| PUT | `/api/settings` | Update Settings |

## inventory & production

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/stock` | Stock |
| GET | `/api/stock/movements` | Movements |
| GET | `/api/stock/ledger` | Ledger |
| POST | `/api/stock/adjustments` | Adjust |
| GET | `/api/purchases` | Purchases |
| POST | `/api/purchases` | Create Purchase |
| GET | `/api/production/plan` | Plan |
| GET | `/api/production/planning` | Production planning from pending orders: how many batches to make to fulfil them. |
| GET | `/api/production/runs` | Runs |
| GET | `/api/production/runs/{run_id}` | Run Detail |
| POST | `/api/production/runs/start` | Start Run |
| POST | `/api/production/runs/{run_id}/complete` | Complete Run |
| POST | `/api/production/runs/{run_id}/reverse` | Reverse Run |
| GET | `/api/production/overheads` | Overheads |
| POST | `/api/production/overheads` | Add Overhead |
| GET | `/api/batches` | Batches |
| GET | `/api/batches/{batch_id}` | Full traceability: batch -> production run (materials, cost, operator) -> dispatches -> customers. |

## sales & receivables

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/orders` | Orders |
| POST | `/api/orders` | Create Order |
| GET | `/api/orders/{oid}` | Order Detail |
| PUT | `/api/orders/{oid}` | Edit Order |
| POST | `/api/orders/{oid}/approve` | Approve |
| POST | `/api/orders/{oid}/reject` | Reject |
| POST | `/api/orders/{oid}/invoice` | Invoice Order |
| POST | `/api/orders/{oid}/approve-and-invoice` | Approve And Invoice |
| GET | `/api/invoices` | Invoices |
| GET | `/api/invoices/{iid}` | Invoice Detail |
| GET | `/api/invoices/{iid}/pdf` | Invoice Pdf |
| GET | `/api/public/invoices/{iid}/pdf` | Signed link for sharing one invoice with the customer (WhatsApp / email) without a login. |
| GET | `/api/invoices/{iid}/share` | Share |
| POST | `/api/invoices/{iid}/dispatch` | Dispatch |
| POST | `/api/invoices/{iid}/cancel` | Cancel |
| GET | `/api/credit-notes` | Credit Notes |
| GET | `/api/payments` | Payments |
| POST | `/api/payments` | Create Payment |
| GET | `/api/receivables` | Receivables List |
| GET | `/api/receivables/{cid}` | Statement |

## reports, dashboard & demo

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/reports` | Catalogue |
| GET | `/api/reports/{key}` | Report |
| GET | `/api/dashboard` | Dashboard |
| GET | `/api/alerts` | Alert Centre |
| GET | `/api/salesman/summary` | My Summary |
| GET | `/api/audit` | Audit Log |
| GET | `/api/demo/status` | Demo Status |
| GET | `/api/demo/benchmark/checks` | Benchmark Checks |
| POST | `/api/demo/benchmark/step/{n}` | Benchmark Step |
| POST | `/api/demo/reset` | Rebuild the demo database. Refused unless the server runs in demo mode and the user types RESET. |

## other

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health |

