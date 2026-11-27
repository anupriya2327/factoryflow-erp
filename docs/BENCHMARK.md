# Section 5 benchmark walkthrough

Three ways to run it, all on the same services and the same data:

1. **On the screens** (what the demo video shows): reset in *Guided demo*, then follow the steps below.
2. **Guided demo page:** sign in as `owner` or `admin`, open *Guided demo*, press **Post** on each step in order.
   The checklist ticks a step as soon as its document exists, however it was entered.
3. **Command line:** `cd backend && ../.venv/bin/python -m app.cli reset --benchmark` prints all checks.

| Step | Who | Where | What to enter | What happens (verify) |
|---|---|---|---|---|
| 1 | production | Purchases → New purchase | Flour, 60 kg, ₹45 | PURCHASE ledger line; flour 160 kg, average rate ₹43.13 (₹43.125) |
| 2 | production | Production runs → Start | Murukku 200 g, 1 batch; issue flour 40, oil 10.5, spice 1.2 | Run `MUR200-YYYYMMDD-01` IN PROGRESS; flour 120, oil 19.5, spice 3.8; the form shows oil +5.00% |
| 3 | production | Run → Record packing and output | Good packets 188; pouches used 188 damaged 6; cartons 9 | Pouches 306, cartons 21, Murukku 238; yield -6.00% flagged; oil +5.00% EXCESS; material ₹4,055 |
| 4 | salesman.a (phone) | New order | Retailer A, Murukku 150 packets | Order SO/2026-27/000N SUBMITTED |
| 5 | admin | Orders → order → Approve & raise GST invoice → Record dispatch | vehicle optional | Stock check OK (238 on hand); invoice ₹7,500 + ₹187.50 CGST + ₹187.50 SGST = ₹7,875; FEFO dispatch 50 + 100; Murukku 88 |
| 6 | salesman.b (phone), then admin | New order; Orders → order | Distributor B, 120 packets | Phone shows 88 available; admin stock check: shortage 32, approval disabled, IGST preview ₹300 on ₹6,000, "make 1 batch"; alert raised |
| 7 | admin | Payments & dues → Record payment | Retailer A, ₹4,000, NEFT | Receipt allocated to the invoice; Retailer A outstanding ₹3,875 |
| 8 | production | Run → Charge overhead | Labour ₹1,200; Gas/power ₹600 | Total ₹5,855; cost per packet ₹31.14; margin ₹18.86 (37.71%) |
| 9 | auditor | Reports & exports | this month | Sales register, GST summary, purchase register, stock summary and ledger, production, cost per packet, collections, outstanding with ageing; Excel/CSV/PDF |

## Expected vs actual

See the table in the README. Every expected figure is matched; the live check list on the *Guided demo* page
reads the database (it does not contain the answers: it compares against the expected values from the
problem statement).

## Why these numbers

* **Flour 120 kg** = 100 opening + 60 purchased - 40 issued. **Oil 19.5 L** = 30 - 10.5. **Spice 3.8 kg** = 5 - 1.2.
* **Pouches 306** = 500 - (188 used + 6 damaged). **Cartons 21** = 30 - 9.
* **Finished goods 238** = 50 + 188; after dispatching 150 → **88**.
* **Yield** (188 - 200) / 200 = **-6%**, beyond the 3% tolerance → flagged.
* **Oil** (10.5 - 10) / 10 = **+5%** → flagged as excess.
* **Invoice**: 150 × ₹50 = ₹7,500 taxable; intra-state (Tamil Nadu → Tamil Nadu) so 5% splits into 2.5% CGST
  (₹187.50) and 2.5% SGST (₹187.50); total ₹7,875.
* **Outstanding** ₹7,875 - ₹4,000 = **₹3,875**.
* **Distributor B**: 120 required - 88 available = **32 short**; Karnataka (29) ≠ Tamil Nadu (33) → **IGST** 5% = ₹300.
* **Cost per packet**: materials ₹4,055 (flour at weighted average ₹43.125 × 40 = ₹1,725; oil 10.5 × 140 = ₹1,470;
  spice 1.2 × 200 = ₹240; pouches 194 × 2.50 = ₹485; cartons 9 × 15 = ₹135) + overheads ₹1,800 = ₹5,855 ÷ 188 = **₹31.14**.
