# FactoryFlow: design note

*Two pages: data model, how stock and BOM consumption are computed, costing and valuation.*

## 1. Data model

```mermaid
erDiagram
  ITEMS ||--o{ STOCK_MOVEMENTS : "every in/out"
  BATCHES ||--o{ STOCK_MOVEMENTS : "finished-goods lot"
  ITEMS ||--o{ BOMS : "finished product"
  BOMS ||--|{ BOM_LINES : "qty per batch"
  BOM_LINES }o--|| ITEMS : "raw / packaging"
  BOMS ||--o{ PRODUCTION_RUNS : "version used"
  PRODUCTION_RUNS ||--|{ RUN_CONSUMPTIONS : "planned vs actual"
  PRODUCTION_RUNS ||--o| BATCHES : "creates"
  PRODUCTION_RUNS ||--o{ OVERHEADS : "labour, gas, power"
  SUPPLIERS ||--o{ PURCHASES : ""
  PURCHASES ||--|{ PURCHASE_LINES : ""
  CUSTOMERS ||--o{ SALES_ORDERS : ""
  USERS ||--o{ SALES_ORDERS : "salesman"
  SALES_ORDERS ||--|{ SALES_ORDER_LINES : ""
  SALES_ORDERS ||--o| INVOICES : "approved -> invoiced"
  INVOICES ||--|{ INVOICE_LINES : "HSN, CGST/SGST/IGST"
  INVOICES ||--o| DISPATCHES : ""
  DISPATCHES ||--|{ DISPATCH_LINES : "batch picked (FEFO)"
  INVOICES ||--o| CREDIT_NOTES : "cancellation"
  CUSTOMERS ||--o{ PAYMENTS : ""
  PAYMENTS ||--|{ PAYMENT_ALLOCATIONS : "against invoices"
  USERS ||--o{ AUDIT_LOGS : "who, when, before/after"
```

* **One `items` table** holds raw materials, packaging and finished products (`item_type`). Each item has one
  stock-keeping unit (kg, l, pcs, pkt); finished products also carry price, HSN, GST rate, packets per carton
  and shelf life. A second pack size is just another finished item with its own BOM.
* **`stock_movements` is the ledger.** Each row has a signed quantity in the item's unit, a valuation rate, a
  signed value, a movement type (OPENING, PURCHASE, PRODUCTION_ISSUE, PRODUCTION_OUTPUT, SALE_DISPATCH,
  SALES_RETURN, ADJUSTMENT, REVERSAL) and the **source document** (`source_type`, `source_id`, `source_ref`).
  There is no balance column anywhere: a balance is always `SUM(qty)` (per batch for finished goods).
* **Documents are never deleted.** Invoices are cancelled by a full-value credit note (goods return to the
  same batches); production runs are reversed by opposite movements. `audit_logs` stores user, time,
  action and before/after JSON for every create, edit, approval, cancellation and sign-in.
* **Exact numbers.** All money and quantities use a `Dec` column type: `NUMERIC(18,4)` on PostgreSQL and
  decimal strings on SQLite, read back as Python `Decimal`. Tax is rounded half-up per line to the paisa;
  the invoice total is rounded to the rupee with an explicit round-off line.

## 2. Stock and BOM consumption

**Units.** `units` lists kg/g, l/ml, pcs, pkt and ctn with exact `Decimal` factors to the base unit of each
dimension. Entered quantities are converted to the item's stock unit before posting (10500 ml becomes 10.5 l). A
carton (`ctn`) is item-specific: for a finished product it means `units_per_carton` packets (2 ctn of
Murukku = 40 packets). Converting across dimensions (kg to l) is rejected.

**A production run has two steps**, matching benchmark steps 2 and 3:

1. **Start** (raw materials go to the floor): for each BOM line, `planned = BOM qty x batches` (converted to the
   stock unit). The supervisor enters what was actually issued; each issue is posted as PRODUCTION_ISSUE at the
   current weighted-average rate. Its value sits in **work in progress** until the run completes.
2. **Complete** (packing): enter good packets, and packaging used and damaged. `actual = used + damaged` is
   issued. Any BOM line nobody entered is assumed issued exactly at standard. The good output is received
   into finished goods as a **new batch** (batch number `MUR200-YYYYMMDD-NN`, expiry = date + shelf life),
   valued at the run's material cost.

**Variance** is computed per material and for yield, with the tolerance in settings (default 3%):

```
material variance %  = (actual - planned) / planned x 100     > +3% EXCESS,  < -3% UNDER (flagged)
yield variance %     = (good output - expected) / expected x 100      |x| > 3% flagged
```

Benchmark: oil (10.5 - 10) / 10 = **+5% EXCESS**; yield (188 - 200) / 200 = **-6% flagged**; pouches 194 vs
200 = -3% (within tolerance, with 6 damaged recorded separately); cartons 9 vs 10 = -10% UNDER, which follows
from the lower output.

**Every balance follows the ledger identity** `opening + receipts - issues (± adjustments) = closing`, which the
stock summary report shows per item and a test asserts for every item. Issues that would take a balance below
zero are refused (HTTP 409), so negative stock cannot occur.

**Sales side.** *Available* finished goods = ledger balance - quantity on approved/invoiced orders not yet
dispatched. Approval is blocked if any line is short; the stock check shows the shortage and the batches to
produce (`ceil(shortage / BOM output)`). Dispatch issues stock **first-expiry-first-out** across batches.

## 3. Costing and valuation

**Valuation: moving (perpetual) weighted average.** Each issue is valued at `stock value / stock quantity`
at that moment. It suits a factory that mixes old and new flour in the same bin; FIFO would need lot tracking
of raw material that the floor does not do, and "last price" misstates cost when prices move.

Flour: (100 kg x ₹42 + 60 kg x ₹45) / 160 kg = **₹43.125/kg**, so 40 kg issued = ₹1,725.

| Material | Issued | Rate | Value |
|---|---|---|---|
| Flour | 40 kg | ₹43.125 | ₹1,725.00 |
| Cooking oil | 10.5 L | ₹140 | ₹1,470.00 |
| Spice mix | 1.2 kg | ₹200 | ₹240.00 |
| 200 g pouches | 194 (188 + 6 damaged) | ₹2.50 | ₹485.00 |
| Cartons | 9 | ₹15 | ₹135.00 |
| **Material cost** | | | **₹4,055.00** |

**Overhead rule.** Labour, gas and power entered *against a run* are charged 100% to that run (₹1,200 +
₹600 = ₹1,800). Overheads entered for a *month* without a run go into a pool shared across that month's
runs in proportion to good packets produced, because packets are the factory's common unit of effort for
snacks of similar size.

```
cost per packet = (material + run overheads + allocated monthly overheads) / good packets
                = (4,055 + 1,800) / 188 = ₹31.1436  ->  ₹31.14
margin          = ₹50.00 - ₹31.14 = ₹18.86 per packet (37.71%)
```

Damaged pouches and the extra oil stay in the cost because they were really consumed; they are also
reported separately as wastage. The stock ledger values finished goods at **material cost** at the moment of
production. Overheads entered later (as in step 8) feed cost per packet and margin, but are not re-posted
into inventory value. This is a deliberate simplification, listed as a known gap in the README.
