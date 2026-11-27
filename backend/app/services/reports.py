"""Auditor reports. Every report returns the same shape so one exporter can
render it to screen, CSV, Excel and PDF:

    {"key", "title", "period", "sections": [{"title", "columns", "rows", "totals"}]}

columns: list of (key, label, type) with type in text | money | qty | pct | date.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (AuditLog, Batch, CreditNote, Customer, Invoice, InvoiceLine, Item, Payment, ProductionRun,
                      Purchase, StockMovement)
from . import costing, inventory, receivables
from .common import ZERO, D, get_setting, money

STATES = {"33": "Tamil Nadu", "29": "Karnataka", "32": "Kerala", "36": "Telangana", "37": "Andhra Pradesh",
          "34": "Puducherry", "27": "Maharashtra"}


def _sec(title, columns, rows, total_keys=()):
    totals = {k: sum((D(r.get(k) or 0) for r in rows), ZERO) for k in total_keys} if rows else {}
    return {"title": title, "columns": [{"key": k, "label": l, "type": t} for k, l, t in columns],
            "rows": rows, "totals": totals}


def _in(d, f, t):
    return (f is None or d >= f) and (t is None or d <= t)


def _invoices(db, f, t):
    return [i for i in db.scalars(select(Invoice).order_by(Invoice.date, Invoice.id)) if _in(i.date, f, t)]


# --------------------------------------------------------------------------- sales
def sales_register(db: Session, f=None, t=None, **_):
    rows = [{"date": i.date, "number": i.number, "customer": i.customer_name, "gstin": i.customer_gstin or "URP",
             "pos": f"{i.place_of_supply}-{STATES.get(i.place_of_supply, '')}", "type": i.supply_type,
             "taxable": i.taxable, "cgst": i.cgst, "sgst": i.sgst, "igst": i.igst, "round_off": i.round_off,
             "total": i.total, "status": i.status, "dispatch": i.dispatch_status} for i in _invoices(db, f, t)]
    cns = [{"date": c.date, "number": c.number, "invoice": c.invoice.number, "reason": c.reason,
            "taxable": c.taxable, "cgst": c.cgst, "sgst": c.sgst, "igst": c.igst, "total": c.total}
           for c in db.scalars(select(CreditNote).order_by(CreditNote.date)) if _in(c.date, f, t)]
    money_cols = [("taxable", "Taxable", "money"), ("cgst", "CGST", "money"), ("sgst", "SGST", "money"),
                  ("igst", "IGST", "money")]
    return {"title": "Sales Register", "sections": [
        _sec("Tax invoices", [("date", "Date", "date"), ("number", "Invoice No", "text"), ("customer", "Customer", "text"),
                              ("gstin", "GSTIN", "text"), ("pos", "Place of supply", "text"), ("type", "Supply", "text"),
                              *money_cols, ("round_off", "Round off", "money"), ("total", "Invoice total", "money"),
                              ("status", "Status", "text"), ("dispatch", "Dispatch", "text")],
             rows, ("taxable", "cgst", "sgst", "igst", "round_off", "total")),
        _sec("Credit notes", [("date", "Date", "date"), ("number", "Credit note", "text"), ("invoice", "Against invoice", "text"),
                              ("reason", "Reason", "text"), *money_cols, ("total", "Total", "money")],
             cns, ("taxable", "cgst", "sgst", "igst", "total")),
    ]}


def sales_by_customer(db: Session, f=None, t=None, **_):
    agg = defaultdict(lambda: {"invoices": 0, "qty": ZERO, "taxable": ZERO, "tax": ZERO, "total": ZERO})
    for i in _invoices(db, f, t):
        if i.status != "POSTED":
            continue
        a = agg[(i.customer_name, i.customer.customer_type, i.customer.state_name)]
        a["invoices"] += 1
        a["qty"] += sum((D(l.qty) for l in i.lines), ZERO)
        a["taxable"] += D(i.taxable)
        a["tax"] += D(i.cgst) + D(i.sgst) + D(i.igst)
        a["total"] += D(i.total)
    rows = [{"customer": k[0], "type": k[1], "state": k[2], **v} for k, v in sorted(agg.items())]
    return {"title": "Customer-wise Sales", "sections": [_sec("Sales by customer", [
        ("customer", "Customer", "text"), ("type", "Type", "text"), ("state", "State", "text"),
        ("invoices", "Invoices", "qty"), ("qty", "Packets", "qty"), ("taxable", "Taxable", "money"),
        ("tax", "GST", "money"), ("total", "Total", "money")], rows, ("invoices", "qty", "taxable", "tax", "total"))]}


def sales_by_product(db: Session, f=None, t=None, **_):
    agg = defaultdict(lambda: {"qty": ZERO, "taxable": ZERO, "tax": ZERO})
    for i in _invoices(db, f, t):
        if i.status != "POSTED":
            continue
        for l in i.lines:
            a = agg[(l.description, l.hsn_code)]
            a["qty"] += D(l.qty)
            a["taxable"] += D(l.taxable)
            a["tax"] += D(l.cgst) + D(l.sgst) + D(l.igst)
    rows = [{"product": k[0], "hsn": k[1], **v, "avg_rate": money(v["taxable"] / v["qty"]) if v["qty"] else ZERO}
            for k, v in sorted(agg.items())]
    return {"title": "Product-wise Sales", "sections": [_sec("Sales by product", [
        ("product", "Product", "text"), ("hsn", "HSN", "text"), ("qty", "Packets", "qty"),
        ("avg_rate", "Avg rate", "money"), ("taxable", "Taxable", "money"), ("tax", "GST", "money")],
        rows, ("qty", "taxable", "tax"))]}


def gst_summary(db: Session, f=None, t=None, **_):
    invs = _invoices(db, f, t)  # cancelled invoices stay; their credit notes offset them
    b2b, b2c, hsn = [], defaultdict(lambda: {"taxable": ZERO, "cgst": ZERO, "sgst": ZERO, "igst": ZERO}), \
        defaultdict(lambda: {"qty": ZERO, "taxable": ZERO, "cgst": ZERO, "sgst": ZERO, "igst": ZERO})
    for i in invs:
        if i.customer_gstin:
            b2b.append({"gstin": i.customer_gstin, "customer": i.customer_name, "number": i.number, "date": i.date,
                        "value": i.total, "pos": f"{i.place_of_supply}-{STATES.get(i.place_of_supply, '')}",
                        "rate": i.lines[0].gst_rate if i.lines else ZERO, "taxable": i.taxable,
                        "igst": i.igst, "cgst": i.cgst, "sgst": i.sgst, "status": i.status})
        else:
            a = b2c[(i.place_of_supply, i.supply_type)]
            for k in ("taxable", "cgst", "sgst", "igst"):
                a[k] += D(getattr(i, k))
        for l in i.lines:
            h = hsn[(l.hsn_code, l.gst_rate)]
            h["qty"] += D(l.qty)
            for k in ("taxable", "cgst", "sgst", "igst"):
                h[k] += D(getattr(l, k))
    cdnr = [{"number": c.number, "date": c.date, "invoice": c.invoice.number, "gstin": c.invoice.customer_gstin or "URP",
             "taxable": c.taxable, "igst": c.igst, "cgst": c.cgst, "sgst": c.sgst, "total": c.total}
            for c in db.scalars(select(CreditNote)) if _in(c.date, f, t)]
    tax_cols = [("taxable", "Taxable value", "money"), ("igst", "IGST", "money"), ("cgst", "CGST", "money"),
                ("sgst", "SGST/UTGST", "money")]
    gross = {k: sum((D(getattr(i, k)) for i in invs), ZERO) for k in ("taxable", "igst", "cgst", "sgst")}
    less = {k: sum((D(c[k]) for c in cdnr), ZERO) for k in ("taxable", "igst", "cgst", "sgst")}
    net = [{"row": "3.1(a) Outward taxable supplies (other than zero rated, nil, exempted)",
            **{k: gross[k] - less[k] for k in gross}}]
    return {"title": "GST Summary (outward supplies)", "note": "Cancelled invoices remain in GSTR-1 and are offset by their credit notes (CDNR).",
            "sections": [
                _sec("GSTR-1 Table 4: B2B invoices", [("gstin", "GSTIN of recipient", "text"), ("customer", "Receiver", "text"),
                     ("number", "Invoice no", "text"), ("date", "Date", "date"), ("value", "Invoice value", "money"),
                     ("pos", "Place of supply", "text"), ("rate", "Rate %", "pct"), *tax_cols, ("status", "Status", "text")],
                     b2b, ("value", "taxable", "igst", "cgst", "sgst")),
                _sec("GSTR-1 Table 7: B2C (others)", [("pos", "Place of supply", "text"), ("type", "Supply", "text"), *tax_cols],
                     [{"pos": k[0], "type": k[1], **v} for k, v in b2c.items()], ("taxable", "igst", "cgst", "sgst")),
                _sec("GSTR-1 Table 9B: Credit notes (registered)", [("number", "Note no", "text"), ("date", "Date", "date"),
                     ("invoice", "Original invoice", "text"), ("gstin", "GSTIN", "text"), *tax_cols, ("total", "Note value", "money")],
                     cdnr, ("taxable", "igst", "cgst", "sgst", "total")),
                _sec("GSTR-1 Table 12: HSN-wise summary", [("hsn", "HSN", "text"), ("rate", "Rate %", "pct"),
                     ("qty", "Quantity (PAC)", "qty"), *tax_cols],
                     [{"hsn": k[0], "rate": k[1], **v} for k, v in hsn.items()], ("qty", "taxable", "igst", "cgst", "sgst")),
                _sec("GSTR-3B Table 3.1 (net of credit notes)", [("row", "Nature of supplies", "text"), *tax_cols], net),
            ]}


# --------------------------------------------------------------------------- purchases
def purchase_register(db: Session, f=None, t=None, **_):
    rows = []
    for p in db.scalars(select(Purchase).order_by(Purchase.date, Purchase.id)):
        if not _in(p.date, f, t):
            continue
        for l in p.lines:
            rows.append({"date": p.date, "number": p.number, "supplier": p.supplier.name,
                         "supplier_invoice": p.supplier_invoice or "", "item": l.item.name,
                         "qty": l.qty, "uom": l.uom, "rate": l.rate, "amount": l.amount, "gst": l.tax,
                         "total": D(l.amount) + D(l.tax)})
    return {"title": "Purchase Register", "sections": [_sec("Purchases", [
        ("date", "Date", "date"), ("number", "Purchase No", "text"), ("supplier", "Supplier", "text"),
        ("supplier_invoice", "Supplier bill", "text"), ("item", "Item", "text"), ("qty", "Qty", "qty"),
        ("uom", "Unit", "text"), ("rate", "Rate", "money"), ("amount", "Amount", "money"),
        ("gst", "GST", "money"), ("total", "Total", "money")], rows, ("amount", "gst", "total"))]}


# --------------------------------------------------------------------------- stock
TYPE_LABEL = {"RAW": "Raw materials", "PACKAGING": "Packaging materials", "FINISHED": "Finished goods"}


def stock_summary(db: Session, f=None, t=None, **_):
    sections = []
    for itype in ("RAW", "PACKAGING", "FINISHED"):
        rows = []
        for it in db.scalars(select(Item).where(Item.item_type == itype).order_by(Item.name)):
            moves = db.scalars(select(StockMovement).where(StockMovement.item_id == it.id)).all()
            opening = sum((D(m.qty) for m in moves if f and m.date < f), ZERO)
            inrange = [m for m in moves if _in(m.date, f, t)]
            receipts = sum((D(m.qty) for m in inrange if D(m.qty) > 0), ZERO)
            issues = sum((-D(m.qty) for m in inrange if D(m.qty) < 0), ZERO)
            closing = opening + receipts - issues
            value = sum((D(m.value) for m in moves if t is None or m.date <= t), ZERO)
            rows.append({"code": it.code, "item": it.name, "uom": it.uom, "opening": opening, "receipts": receipts,
                         "issues": issues, "closing": closing, "value": money(value),
                         "avg_rate": money(value / closing) if closing else ZERO, "reorder_level": it.reorder_level,
                         "status": "LOW" if closing < D(it.reorder_level) else "OK"})
        sections.append(_sec(TYPE_LABEL[itype], [
            ("code", "Code", "text"), ("item", "Item", "text"), ("uom", "Unit", "text"), ("opening", "Opening", "qty"),
            ("receipts", "Receipts", "qty"), ("issues", "Issues / sales", "qty"), ("closing", "Closing", "qty"),
            ("avg_rate", "Avg rate", "money"), ("value", "Value (WAC)", "money"), ("reorder_level", "Reorder at", "qty"),
            ("status", "Status", "text")], rows, ("value",)))
    return {"title": "Stock Summary", "note": "Opening + receipts - issues = closing. Valued at moving weighted-average cost.",
            "sections": sections}


def stock_ledger(db: Session, f=None, t=None, item_id: int | None = None, **_):
    items = [db.get(Item, item_id)] if item_id else db.scalars(select(Item).order_by(Item.item_type, Item.name)).all()
    sections = []
    for it in items:
        moves = db.scalars(select(StockMovement).where(StockMovement.item_id == it.id)
                           .order_by(StockMovement.date, StockMovement.id)).all()
        if not moves:
            continue
        bal = sum((D(m.qty) for m in moves if f and m.date < f), ZERO)
        val = sum((D(m.value) for m in moves if f and m.date < f), ZERO)
        rows = [{"date": f, "type": "OPENING BALANCE", "ref": "", "batch": "", "in": ZERO, "out": ZERO,
                 "rate": ZERO, "value": ZERO, "balance": bal, "balance_value": val, "remarks": ""}] if f else []
        for m in moves:
            if not _in(m.date, f, t):
                continue
            bal += D(m.qty)
            val += D(m.value)
            rows.append({"date": m.date, "type": m.movement_type, "ref": m.source_ref,
                         "batch": m.batch.batch_no if m.batch else "", "in": D(m.qty) if D(m.qty) > 0 else ZERO,
                         "out": -D(m.qty) if D(m.qty) < 0 else ZERO, "rate": m.rate, "value": m.value,
                         "balance": bal, "balance_value": money(val), "remarks": m.remarks or ""})
        sections.append(_sec(f"{it.name} ({it.uom})", [
            ("date", "Date", "date"), ("type", "Movement", "text"), ("ref", "Source document", "text"),
            ("batch", "Batch", "text"), ("in", "In", "qty"), ("out", "Out", "qty"), ("rate", "Rate", "money"),
            ("value", "Value", "money"), ("balance", "Balance", "qty"), ("balance_value", "Balance value", "money"),
            ("remarks", "Remarks", "text")], rows))
    return {"title": "Stock Ledger", "sections": sections}


def batch_report(db: Session, f=None, t=None, **_):
    rows = []
    for b in db.scalars(select(Batch).order_by(Batch.expiry_date)):
        bal = inventory.balance(db, b.item_id, batch_id=b.id)
        rows.append({"batch": b.batch_no, "product": b.item.name, "mfg": b.mfg_date, "expiry": b.expiry_date,
                     "produced": b.qty_produced, "balance": bal, "days_to_expiry": (b.expiry_date - date.today()).days})
    return {"title": "Batch & Expiry Register", "sections": [_sec("Finished-goods batches (FEFO order)", [
        ("batch", "Batch", "text"), ("product", "Product", "text"), ("mfg", "Mfg date", "date"),
        ("expiry", "Expiry", "date"), ("produced", "Produced", "qty"), ("balance", "In stock", "qty"),
        ("days_to_expiry", "Days to expiry", "qty")], rows, ("produced", "balance"))]}


# --------------------------------------------------------------------------- production & costing
def production_report(db: Session, f=None, t=None, **_):
    runs = [r for r in db.scalars(select(ProductionRun).order_by(ProductionRun.date, ProductionRun.id)) if _in(r.date, f, t)]
    rrows, crows = [], []
    for r in runs:
        damaged_value = sum((D(c.damaged_qty) * D(c.rate) for c in r.consumptions), ZERO)
        rrows.append({"batch": r.batch_no, "date": r.date, "product": r.product.name, "bom": f"v{r.bom_version}",
                      "batches": r.batches, "expected": r.expected_output, "actual": r.actual_output,
                      "shortfall": D(r.expected_output) - D(r.actual_output), "yield_var": r.yield_variance_pct,
                      "flag": "FLAGGED" if r.yield_flagged else "OK", "material_cost": r.material_cost,
                      "wastage_value": money(damaged_value), "status": r.status})
        for c in r.consumptions:
            crows.append({"batch": r.batch_no, "item": c.item.name, "uom": c.item.uom, "planned": c.planned_qty,
                          "actual": c.actual_qty, "damaged": c.damaged_qty, "variance": c.variance_qty,
                          "variance_pct": c.variance_pct, "flag": c.flag, "rate": c.rate, "value": c.value,
                          "variance_value": money(D(c.variance_qty) * D(c.rate))})
    return {"title": "Production Report", "note": "Variance % = (actual - planned) / planned x 100; flagged beyond the tolerance.",
            "sections": [
                _sec("Runs: planned vs actual yield", [("batch", "Batch", "text"), ("date", "Date", "date"),
                     ("product", "Product", "text"), ("bom", "BOM", "text"), ("batches", "Batches", "qty"),
                     ("expected", "Expected", "qty"), ("actual", "Actual good", "qty"), ("shortfall", "Shortfall", "qty"),
                     ("yield_var", "Yield var %", "pct"), ("flag", "Yield flag", "text"),
                     ("material_cost", "Material cost", "money"), ("wastage_value", "Damaged value", "money"),
                     ("status", "Status", "text")], rrows, ("expected", "actual", "material_cost", "wastage_value")),
                _sec("Material consumption: planned vs actual", [("batch", "Batch", "text"), ("item", "Material", "text"),
                     ("uom", "Unit", "text"), ("planned", "Planned", "qty"), ("actual", "Actual", "qty"),
                     ("damaged", "of which damaged", "qty"), ("variance", "Variance", "qty"),
                     ("variance_pct", "Variance %", "pct"), ("flag", "Flag", "text"), ("rate", "WAC rate", "money"),
                     ("value", "Value", "money"), ("variance_value", "Variance value", "money")],
                     crows, ("value", "variance_value")),
            ]}


def costing_report(db: Session, f=None, t=None, **_):
    runs = [r for r in db.scalars(select(ProductionRun).where(ProductionRun.status == "COMPLETED")
                                  .order_by(ProductionRun.date)) if _in(r.date, f, t)]
    rows = [costing.run_cost(db, r) for r in runs]
    return {"title": "Cost per Packet", "note": "Materials at moving weighted-average cost; run-specific overheads charged "
            "to the run; monthly overheads allocated by good packets produced.",
            "sections": [
                _sec("By production run", [("batch_no", "Batch", "text"), ("product", "Product", "text"),
                     ("good_output", "Good packets", "qty"), ("material_cost", "Material", "money"),
                     ("labour", "Labour", "money"), ("gas_power", "Gas/power", "money"), ("other", "Other", "money"),
                     ("allocated_monthly_overhead", "Allocated monthly OH", "money"), ("total_cost", "Total cost", "money"),
                     ("cost_per_packet", "Cost / packet", "money"), ("selling_price", "Price", "money"),
                     ("margin_per_packet", "Margin / packet", "money"), ("margin_pct", "Margin %", "pct")],
                     rows, ("good_output", "material_cost", "overhead_cost", "total_cost")),
                _sec("By product", [("product", "Product", "text"), ("runs", "Runs", "qty"),
                     ("good_output", "Good packets", "qty"), ("material_cost", "Material", "money"),
                     ("overhead_cost", "Overheads", "money"), ("total_cost", "Total", "money"),
                     ("cost_per_packet", "Cost / packet", "money"), ("selling_price", "Price", "money"),
                     ("margin_per_packet", "Margin / packet", "money"), ("margin_pct", "Margin %", "pct")],
                     costing.product_costs(db, f, t)),
            ]}


# --------------------------------------------------------------------------- receivables
def collections(db: Session, f=None, t=None, **_):
    rows = []
    for p in db.scalars(select(Payment).order_by(Payment.date, Payment.id)):
        if not _in(p.date, f, t):
            continue
        alloc = ", ".join(f"{a.invoice.number}: {a.amount}" for a in p.allocations) or "On account"
        rows.append({"date": p.date, "number": p.number, "customer": p.customer.name, "mode": p.mode,
                     "reference": p.reference or "", "amount": p.amount, "allocated_to": alloc})
    return {"title": "Payments & Collections", "sections": [_sec("Receipts", [
        ("date", "Date", "date"), ("number", "Receipt", "text"), ("customer", "Customer", "text"), ("mode", "Mode", "text"),
        ("reference", "Reference", "text"), ("amount", "Amount", "money"), ("allocated_to", "Allocated to", "text")],
        rows, ("amount",))]}


def outstanding(db: Session, f=None, t=None, **_):
    rows = receivables.ageing(db, t)
    return {"title": "Outstanding Receivables & Ageing", "note": f"As of {t or date.today()}. Ageing by invoice date.",
            "sections": [_sec("By customer", [
                ("customer", "Customer", "text"), ("state", "State", "text"), ("invoiced", "Invoiced", "money"),
                ("credited", "Credit notes", "money"), ("received", "Received", "money"),
                ("outstanding", "Outstanding", "money"), ("age_0-30", "0-30 days", "money"),
                ("age_31-60", "31-60", "money"), ("age_61-90", "61-90", "money"), ("age_90+", "90+", "money"),
                ("overdue", "Past due date", "money"), ("credit_limit", "Credit limit", "money")],
                rows, ("invoiced", "credited", "received", "outstanding", "age_0-30", "age_31-60", "age_61-90",
                       "age_90+", "overdue"))]}


def audit_report(db: Session, f=None, t=None, entity_type: str | None = None, **_):
    rows = []
    for a in db.scalars(select(AuditLog).order_by(AuditLog.ts.desc(), AuditLog.id.desc())):
        if not _in(a.ts.date(), f, t) or (entity_type and a.entity_type != entity_type):
            continue
        rows.append({"ts": a.ts.isoformat(sep=" "), "user": a.username, "action": a.action,
                     "entity": a.entity_type, "ref": a.entity_ref or "", "summary": a.summary,
                     "changes": _changes(a)})
    return {"title": "Audit Trail", "sections": [_sec("Who did what, when", [
        ("ts", "Time", "text"), ("user", "User", "text"), ("action", "Action", "text"), ("entity", "Record", "text"),
        ("ref", "Reference", "text"), ("summary", "Summary", "text"), ("changes", "Before → after", "text")], rows)]}


def _changes(a: AuditLog) -> str:
    if not a.before:
        return ""
    try:
        return f"{json.loads(a.before)} → {json.loads(a.after) if a.after else ''}"[:300]
    except ValueError:
        return ""


REPORTS = {
    "sales-register": sales_register, "sales-by-customer": sales_by_customer, "sales-by-product": sales_by_product,
    "gst-summary": gst_summary, "purchase-register": purchase_register, "stock-summary": stock_summary,
    "stock-ledger": stock_ledger, "batches": batch_report, "production": production_report,
    "costing": costing_report, "collections": collections, "outstanding": outstanding, "audit": audit_report,
}


def run_report(db: Session, key: str, f: date | None, t: date | None, **params) -> dict:
    rep = REPORTS[key](db, f, t, **params)
    rep["key"] = key
    rep["period"] = {"from": f, "to": t}
    rep["company"] = get_setting(db, "company_name", "FactoryFlow")
    return rep
