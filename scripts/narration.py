"""Narration for the demo video: one entry per scene, in the order of section 5.

This file is the single source for both the spoken audio (macOS `say`, or any TTS)
and demo/video-script.md (regenerate with `python scripts/record_demo.py --script-only`).
"""

SCENES = [
    ("s01_intro", "Introduction", "card",
     "FactoryFlow is an integrated order-to-audit system for small food manufacturers. "
     "In a typical snack factory, orders come in by phone, invoices are made in one tool, stock lives in a notebook "
     "and production is tracked on paper. FactoryFlow enters each transaction once, at its source, and flows it into "
     "stock, production, costing and accounts. This video runs the section five benchmark end to end, on the real application."),
    ("s02_login_dashboard", "Login, roles and owner dashboard", "desktop",
     "Each role signs in to its own screens: salesman, factory admin, production supervisor, auditor and owner. "
     "The owner dashboard is calculated live from posted transactions: revenue, production volume, yield, cost per packet, "
     "inventory value and receivables, compared with last month's sample activity. "
     "Alerts are fixed business rules over the ledger. Right now, Murukku stock is fifty packets, below its reorder level."),
    ("s03_purchase", "Step 1: purchase of flour", "desktop",
     "Step one. The production supervisor records a purchase of sixty kilograms of flour at forty-five rupees a kilo. "
     "Receiving it posts a purchase line to the stock ledger. Flour is now one hundred and sixty kilograms, and its moving "
     "weighted-average rate becomes forty-three rupees and about thirteen paise, because the opening hundred kilos cost forty-two."),
    ("s04_start_run", "Step 2: BOM and material issue", "desktop",
     "Step two. The bill of materials says one batch of Murukku uses forty kilos of flour, ten litres of oil, one point two "
     "kilos of spice mix, two hundred pouches and ten cartons, and should give two hundred packets. "
     "The supervisor starts a run and issues forty kilos of flour, ten and a half litres of oil, which is half a litre over "
     "standard, and the spice mix. The form already shows plus five percent on oil."),
    ("s05_complete_run", "Step 3: output, wastage and variance", "desktop",
     "Step three. At packing, one hundred and eighty-eight good packets come out, six pouches are damaged and nine cartons are used. "
     "On saving, packaging stock goes down and finished goods go up by one hundred and eighty-eight, as a new batch with an expiry date. "
     "Variances are worked out automatically. Oil is plus five percent, flagged as excess. Yield is minus six percent against "
     "two hundred expected, also flagged. Material cost is four thousand and fifty-five rupees at weighted-average rates."),
    ("s06_salesman_a", "Step 4: salesman order on mobile", "mobile",
     "Step four. Salesman A is out in the field with a phone. Pick Retailer A, enter one hundred and fifty packets, and the price comes "
     "from the price list. Submitting sends the order straight to the factory: no phone call, no WhatsApp, no re-typing. "
     "If the network drops, the order is saved on the phone and synced later, without duplicates."),
    ("s07_admin_invoice", "Step 5: approval, GST invoice and dispatch", "desktop",
     "Step five. The factory admin opens the order. The stock check shows two hundred and thirty-eight packets on hand, so stock covers it. "
     "Approve and raise the GST invoice. Retailer A is in Tamil Nadu, like the factory, so five percent GST is split into CGST and SGST: "
     "seven thousand five hundred taxable, one hundred and eighty-seven fifty each, seven thousand eight hundred and seventy-five in total. "
     "Invoices are numbered by financial year, and the PDF can be shared on WhatsApp or email. "
     "Recording the dispatch issues stock first-expiry-first-out: fifty packets from the opening batch and one hundred from today's run, "
     "leaving eighty-eight."),
    ("s08_salesman_b", "Step 6: Distributor B order", "mobile",
     "Step six. Salesman B orders one hundred and twenty packets for Distributor B, in Karnataka. The phone shows only eighty-eight "
     "available, but the order can still be placed for the factory to decide."),
    ("s09_shortage", "Step 6: insufficient stock handling", "desktop",
     "On the admin screen, the stock check finds a shortage of thirty-two packets, so approval is blocked. "
     "Because this is an inter-state supply, the preview shows IGST: three hundred rupees on six thousand. "
     "The planner suggests making one more batch, and the alert centre raises the same shortage."),
    ("s10_payment", "Step 7: payment and outstanding", "desktop",
     "Step seven. A payment of four thousand rupees from Retailer A is recorded and matched to the invoice. "
     "Retailer A now owes three thousand eight hundred and seventy-five rupees, shown with ageing by invoice date."),
    ("s11_costing", "Step 8: overheads and cost per packet", "desktop",
     "Step eight. Labour of twelve hundred rupees and gas and power of six hundred are charged to the run. "
     "The cost build-up is four thousand and fifty-five for materials plus eighteen hundred overheads: five thousand eight hundred "
     "and fifty-five rupees for one hundred and eighty-eight good packets. That is thirty-one rupees and fourteen paise per packet, "
     "a margin of eighteen rupees eighty-six against the fifty-rupee price."),
    ("s12_inventory", "Inventory ledger, traceability and alerts", "desktop",
     "Every balance comes from the stock ledger. Flour is one hundred and twenty kilos, oil nineteen and a half litres, spice mix three point eight, "
     "pouches three hundred and six, cartons twenty-one, and Murukku eighty-eight packets. "
     "The flour ledger lists each movement with its source document. Batch traceability links today's batch to its materials, cost, "
     "operator and the invoice it left on. Oil and cartons are now below their reorder levels, so the alert centre flags them."),
    ("s13_reports", "Step 9: reports, exports and audit trail", "desktop",
     "Step nine. The auditor has read-only access. The sales register, a GST summary shaped like GSTR-1 and GSTR-3B, the stock summary "
     "and ledger, the production report with planned against actual, cost per packet, and receivables ageing are filtered by date and "
     "exported to Excel, CSV or PDF. The audit trail records who did what and when, with before and after values for edits. "
     "Posted invoices are never deleted: they are cancelled with a credit note."),
    ("s14_checks", "Benchmark verification", "desktop",
     "Finally, the guided demo page compares the live database with every expected section five result. All fifteen checks pass, "
     "and the owner dashboard now reflects the month's sales, production, costs and dues."),
    ("s15_outro", "Conclusion", "card",
     "FactoryFlow is built with React, TypeScript and Tailwind, on a FastAPI and SQLAlchemy back end with SQLite or PostgreSQL. "
     "Money and quantities use exact decimals, stock is always derived from the ledger, and automated tests check the benchmark. Thank you for watching."),
]
