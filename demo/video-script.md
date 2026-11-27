# FactoryFlow demo video: narration and scene timings

Generated from `scripts/narration.py` by `scripts/record_demo.py`. The video walks through the section 5 benchmark in the order of the problem statement, on the real running application (React + FastAPI), showing both the mobile salesman view and the desktop admin views.

| # | Scene | View | Narration length |
|---|---|---|---|
| 1 | Introduction | card | 24.2 s (starts 0:00) |
| 2 | Login, roles and owner dashboard | desktop | 25.1 s (starts 0:24) |
| 3 | Step 1: purchase of flour | desktop | 19.9 s (starts 0:49) |
| 4 | Step 2: BOM and material issue | desktop | 23.6 s (starts 1:09) |
| 5 | Step 3: output, wastage and variance | desktop | 27.5 s (starts 1:32) |
| 6 | Step 4: salesman order on mobile | mobile | 19.1 s (starts 2:00) |
| 7 | Step 5: approval, GST invoice and dispatch | desktop | 36.9 s (starts 2:19) |
| 8 | Step 6: Distributor B order | mobile | 11.0 s (starts 2:56) |
| 9 | Step 6: insufficient stock handling | desktop | 16.7 s (starts 3:07) |
| 10 | Step 7: payment and outstanding | desktop | 11.3 s (starts 3:24) |
| 11 | Step 8: overheads and cost per packet | desktop | 21.6 s (starts 3:35) |
| 12 | Inventory ledger, traceability and alerts | desktop | 26.2 s (starts 3:57) |
| 13 | Step 9: reports, exports and audit trail | desktop | 27.3 s (starts 4:23) |
| 14 | Benchmark verification | desktop | 11.8 s (starts 4:50) |
| 15 | Conclusion | card | 16.1 s (starts 5:02) |

Scene timings in the final video are the narration length plus the on-screen action, see `demo/video_validation.json` for the measured file.

## 1. Introduction

*View: card · id `s01_intro`*

FactoryFlow is an integrated order-to-audit system for small food manufacturers. In a typical snack factory, orders come in by phone, invoices are made in one tool, stock lives in a notebook and production is tracked on paper. FactoryFlow enters each transaction once, at its source, and flows it into stock, production, costing and accounts. This video runs the section five benchmark end to end, on the real application.

## 2. Login, roles and owner dashboard

*View: desktop · id `s02_login_dashboard`*

Each role signs in to its own screens: salesman, factory admin, production supervisor, auditor and owner. The owner dashboard is calculated live from posted transactions: revenue, production volume, yield, cost per packet, inventory value and receivables, compared with last month's sample activity. Alerts are fixed business rules over the ledger. Right now, Murukku stock is fifty packets, below its reorder level.

## 3. Step 1: purchase of flour

*View: desktop · id `s03_purchase`*

Step one. The production supervisor records a purchase of sixty kilograms of flour at forty-five rupees a kilo. Receiving it posts a purchase line to the stock ledger. Flour is now one hundred and sixty kilograms, and its moving weighted-average rate becomes forty-three rupees and about thirteen paise, because the opening hundred kilos cost forty-two.

## 4. Step 2: BOM and material issue

*View: desktop · id `s04_start_run`*

Step two. The bill of materials says one batch of Murukku uses forty kilos of flour, ten litres of oil, one point two kilos of spice mix, two hundred pouches and ten cartons, and should give two hundred packets. The supervisor starts a run and issues forty kilos of flour, ten and a half litres of oil, which is half a litre over standard, and the spice mix. The form already shows plus five percent on oil.

## 5. Step 3: output, wastage and variance

*View: desktop · id `s05_complete_run`*

Step three. At packing, one hundred and eighty-eight good packets come out, six pouches are damaged and nine cartons are used. On saving, packaging stock goes down and finished goods go up by one hundred and eighty-eight, as a new batch with an expiry date. Variances are worked out automatically. Oil is plus five percent, flagged as excess. Yield is minus six percent against two hundred expected, also flagged. Material cost is four thousand and fifty-five rupees at weighted-average rates.

## 6. Step 4: salesman order on mobile

*View: mobile · id `s06_salesman_a`*

Step four. Salesman A is out in the field with a phone. Pick Retailer A, enter one hundred and fifty packets, and the price comes from the price list. Submitting sends the order straight to the factory: no phone call, no WhatsApp, no re-typing. If the network drops, the order is saved on the phone and synced later, without duplicates.

## 7. Step 5: approval, GST invoice and dispatch

*View: desktop · id `s07_admin_invoice`*

Step five. The factory admin opens the order. The stock check shows two hundred and thirty-eight packets on hand, so stock covers it. Approve and raise the GST invoice. Retailer A is in Tamil Nadu, like the factory, so five percent GST is split into CGST and SGST: seven thousand five hundred taxable, one hundred and eighty-seven fifty each, seven thousand eight hundred and seventy-five in total. Invoices are numbered by financial year, and the PDF can be shared on WhatsApp or email. Recording the dispatch issues stock first-expiry-first-out: fifty packets from the opening batch and one hundred from today's run, leaving eighty-eight.

## 8. Step 6: Distributor B order

*View: mobile · id `s08_salesman_b`*

Step six. Salesman B orders one hundred and twenty packets for Distributor B, in Karnataka. The phone shows only eighty-eight available, but the order can still be placed for the factory to decide.

## 9. Step 6: insufficient stock handling

*View: desktop · id `s09_shortage`*

On the admin screen, the stock check finds a shortage of thirty-two packets, so approval is blocked. Because this is an inter-state supply, the preview shows IGST: three hundred rupees on six thousand. The planner suggests making one more batch, and the alert centre raises the same shortage.

## 10. Step 7: payment and outstanding

*View: desktop · id `s10_payment`*

Step seven. A payment of four thousand rupees from Retailer A is recorded and matched to the invoice. Retailer A now owes three thousand eight hundred and seventy-five rupees, shown with ageing by invoice date.

## 11. Step 8: overheads and cost per packet

*View: desktop · id `s11_costing`*

Step eight. Labour of twelve hundred rupees and gas and power of six hundred are charged to the run. The cost build-up is four thousand and fifty-five for materials plus eighteen hundred overheads: five thousand eight hundred and fifty-five rupees for one hundred and eighty-eight good packets. That is thirty-one rupees and fourteen paise per packet, a margin of eighteen rupees eighty-six against the fifty-rupee price.

## 12. Inventory ledger, traceability and alerts

*View: desktop · id `s12_inventory`*

Every balance comes from the stock ledger. Flour is one hundred and twenty kilos, oil nineteen and a half litres, spice mix three point eight, pouches three hundred and six, cartons twenty-one, and Murukku eighty-eight packets. The flour ledger lists each movement with its source document. Batch traceability links today's batch to its materials, cost, operator and the invoice it left on. Oil and cartons are now below their reorder levels, so the alert centre flags them.

## 13. Step 9: reports, exports and audit trail

*View: desktop · id `s13_reports`*

Step nine. The auditor has read-only access. The sales register, a GST summary shaped like GSTR-1 and GSTR-3B, the stock summary and ledger, the production report with planned against actual, cost per packet, and receivables ageing are filtered by date and exported to Excel, CSV or PDF. The audit trail records who did what and when, with before and after values for edits. Posted invoices are never deleted: they are cancelled with a credit note.

## 14. Benchmark verification

*View: desktop · id `s14_checks`*

Finally, the guided demo page compares the live database with every expected section five result. All fifteen checks pass, and the owner dashboard now reflects the month's sales, production, costs and dues.

## 15. Conclusion

*View: card · id `s15_outro`*

FactoryFlow is built with React, TypeScript and Tailwind, on a FastAPI and SQLAlchemy back end with SQLite or PostgreSQL. Money and quantities use exact decimals, stock is always derived from the ledger, and automated tests check the benchmark. Thank you for watching.
