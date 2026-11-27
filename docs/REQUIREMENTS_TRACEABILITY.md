# Requirements traceability matrix

Source: `docs/source/problem_statement.md`. Tests: `backend/tests/` (pytest, API + services) and
`tests/e2e/test_ui_benchmark.py` (Playwright, real browser). Video scenes: `demo/video-script.md`.

| # | Requirement | Feature / screen | Endpoint(s) | Entities | Test | Video |
|---|---|---|---|---|---|---|
| 3 | Role-based access (salesman, admin, production, auditor, owner) | Sign-in, role menus, route guards | `POST /api/auth/login`, `require(...)` on every route | users | `test_api.py::test_role_restrictions` | s02, every scene signs in as its role |
| 4.1 | Salesman picks customer, adds products, submits | Mobile *New order* | `GET /api/customers`, `GET /api/pricelist`, `POST /api/orders` | sales_orders, sales_order_lines | e2e `s06_salesman_a`, `s08_salesman_b` | s06, s08 |
| 4.1 | Price from price list; customer price optional | Price shown per product | `GET /api/pricelist?customer_id=` | items.selling_price, customer_prices | `test_benchmark_through_the_api` | s06 |
| 4.1 | Offline capture and sync | Outbox in the phone, auto-sync on reconnect, idempotent `client_uuid` | `POST /api/orders` (client_uuid) | sales_orders.client_uuid | `test_offline_order_resync_is_idempotent` | s06 (narrated) |
| 4.1 | Salesman sees status and customer-wise sales | *My orders* (status track), *My customers* | `GET /api/orders`, `GET /api/salesman/summary` | sales_orders | `test_role_restrictions` (own orders only) | – |
| 4.2 | Admin edits qty/price, approves/rejects | *Order detail* | `PUT /api/orders/{id}`, `/approve`, `/reject` | sales_orders, audit_logs | `test_admin_edit_is_audited_with_before_and_after` | s07 |
| 4.2 | Stock check before approval | Stock check panel (on hand, reserved, available, shortage, batches to make) | `GET /api/orders/{id}` (stock_check) | stock_movements | `test_cannot_approve_order_beyond_available_stock`, `test_reserved_stock_counts_against_later_orders` | s07, s09 |
| 4.2 | GST invoice: GSTIN, HSN, taxable, CGST/SGST or IGST, FY numbering | *Invoice detail*, PDF | `POST /api/orders/{id}/approve-and-invoice` | invoices, invoice_lines, sequences | `test_units_and_tax.py`, `test_invoice_numbers_are_sequential_per_financial_year` | s07 |
| 4.2 | PDF download and share (WhatsApp / email) | Preview, Download, WhatsApp, Email buttons; signed public link | `GET /api/invoices/{id}/pdf`, `/share`, `/api/public/invoices/{id}/pdf` | invoices | `test_benchmark_through_the_api` (PDF + share link) | s07 (PDF shown) |
| 4.2 | Dispatch reduces finished goods; returns optional | Record dispatch (FEFO), credit note returns goods | `POST /api/invoices/{id}/dispatch`, `/cancel` | dispatches, dispatch_lines, credit_notes | `test_fefo_dispatch_takes_the_opening_batch_first`, `test_cancelling_a_dispatched_invoice_...` | s07 |
| 4.2 | Payments against invoices, outstanding | *Payments & dues* | `POST /api/payments`, `GET /api/receivables` | payments, payment_allocations | `test_benchmark_through_the_api` | s10 |
| 4.3 | BOM per product with yield | *Bill of materials* (versions) | `GET/POST /api/boms` | boms, bom_lines | `test_step_by_step_values` | s04 |
| 4.3 | Run records product, issue, expected, actual, wastage | *Start run* + *Record output* | `POST /api/production/runs/start`, `/{id}/complete` | production_runs, run_consumptions, batches | `test_step_by_step_values`, e2e s04/s05 | s04, s05 |
| 4.3 | Saving a run moves raw down, FG up | Ledger postings shown on run | same | stock_movements | `test_every_balance_equals_the_sum_of_its_movements` | s05 |
| 4.3 | Planned vs actual, flags beyond tolerance | Variance table, yield flag, alerts | `GET /api/production/runs/{id}` | run_consumptions | `test_step_by_step_values` (+5% oil, -6% yield) | s05 |
| 4.3 | Unit conversion kg, g, L, ml, pcs, pkt, cartons | Purchase/BOM/order units | all write endpoints | units | `test_mass_and_volume_conversions_are_exact`, `test_cartons_...`, API test issues oil in ml | s06 (cartons toggle) |
| 4.4 | Raw, packaging, WIP, finished balances | *Stock summary* (WIP card) | `GET /api/stock` | stock_movements, production_runs | `test_stock_summary_identity_...` | s03, s12 |
| 4.4 | Opening + receipts - issues = closing; ledger with source doc | *Stock ledger* | `GET /api/reports/stock-ledger` | stock_movements | `test_every_movement_points_to_a_source_document` | s12 |
| 4.4 | Batch numbers and expiry (strong plus) | *Batch traceability*, near-expiry alert | `GET /api/batches`, `/batches/{id}` | batches | `test_fefo_dispatch_...` | s07, s12 |
| 4.5 | Material cost per run from purchase rates (method justified) | Run cost build-up | `GET /api/production/runs/{id}` | run_consumptions | `test_step_by_step_values` (WAC 43.125) | s05, s11 |
| 4.5 | Overheads per run / per month with allocation rule | Charge overhead to run; monthly pool | `POST /api/production/overheads` | overheads | `test_monthly_overheads_are_allocated_by_output` | s11 |
| 4.5 | Cost per packet and margin | *Cost per packet* | `GET /api/reports/costing` | – (computed) | `test_step_by_step_values` (₹31.14) | s11 |
| 4.6 | Sales register, customer-wise, product-wise | *Reports* | `GET /api/reports/{sales-register,sales-by-customer,sales-by-product}` | invoices | `test_benchmark_through_the_api` | s13 |
| 4.6 | GST summary mapping to GSTR-1 / 3B | *Reports > GST summary* (B2B, B2C, CDNR, HSN, 3.1) | `GET /api/reports/gst-summary` | invoices, credit_notes | `test_cancelling_a_dispatched_invoice_...` | s13 |
| 4.6 | Purchase register | *Reports* | `GET /api/reports/purchase-register` | purchases | – | s13 (menu) |
| 4.6 | Stock summary and ledger | *Reports*, *Stock* | `stock-summary`, `stock-ledger` | stock_movements | `test_stock_summary_identity_...` | s12, s13 |
| 4.6 | Production report planned vs actual | *Reports > Production* | `GET /api/reports/production` | production_runs | `test_benchmark_through_the_api` | s13 |
| 4.6 | Collections, outstanding with ageing | *Reports*, *Payments & dues* | `collections`, `outstanding` | payments | `test_benchmark_through_the_api` | s10, s13 |
| 4.6 | Filter by date, export Excel/CSV and PDF | Date range + export buttons | `?date_from=&date_to=&format=xlsx|csv|pdf` | – | `test_benchmark_through_the_api` (xlsx, csv, pdf) | s13 |
| 5 | Benchmark end to end, exact data | Seed + guided demo + live checks | `python -m app.cli reset --benchmark`, `/api/demo/*` | all | `test_all_section5_checks_pass`, API and e2e runs | s03 to s14 |
| 6 | Owner dashboard | *Dashboard* | `GET /api/dashboard` | all | `test_dashboard_and_alerts_come_from_data` | s02, s14 |
| 6 | Variance alerts beyond tolerance | *Alert centre* | `GET /api/alerts` | – (rules) | `test_dashboard_and_alerts_come_from_data` | s09, s12 |
| 6 stretch | Reorder levels and low-stock alerts | Alert centre, stock status | `GET /api/alerts` | items.reorder_level | same | s12 |
| 6 stretch | Production planning from pending orders | Banner on *Production runs*, stock check | `GET /api/production/planning` | sales_orders, boms | `test_step_by_step_values` (batches_to_produce) | s09 |
| 7 | Real DB, ledger-derived balances | SQLAlchemy models | – | stock_movements | ledger integrity tests | s12 |
| 7 | Decimal money, no float drift | `Dec` column, `Decimal` maths | – | – | `test_no_float_drift_over_many_lines`, rounding test | – |
| 7 | Traceability | source_type/source_ref on every movement | – | stock_movements | `test_every_movement_points_to_a_source_document` | s12 |
| 7 | Audit trail; credit note instead of delete | *Audit trail*, Cancel button | `GET /api/audit`, `POST /api/invoices/{id}/cancel` | audit_logs, credit_notes | `test_admin_edit_is_audited_...`, `test_cancelling_...` | s13 |
| 7 | Seed data for section 5 | `backend/app/seed.py`, CLI | `python -m app.cli reset` | – | every test fixture | – |
| 7 | Deployability | `./start.sh`, `start.ps1`, Docker Compose | – | – | local run verified; Docker not run here | – |
| 8 | README, design note, video, run command, test logins | `README.md`, `docs/DESIGN_NOTE.md`, `demo/` | – | – | – | – |

Additional product features added on top of the brief: batch traceability page, alert centre (inventory,
production, finance rules), executive dashboard with month-on-month comparison, guided demo mode with live
benchmark checks and a guarded reset.
