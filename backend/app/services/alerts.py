"""Deterministic operational alerts, computed live from the database on every request.

No alert is stored or invented: each one is a rule over ledger/document data, and
carries severity, date, description, the related record and a suggested action.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Batch, Customer, Item, ProductionRun, SalesOrder
from . import inventory, receivables
from .common import D, get_setting, tolerance


def _a(category, rule, severity, on, title, description, ref_type, ref, link, action):
    return {"category": category, "rule": rule, "severity": severity, "date": on, "title": title,
            "description": description, "related_type": ref_type, "related_ref": ref, "link": link,
            "suggested_action": action}


def compute(db: Session, today: date | None = None) -> list[dict]:
    today = today or date.today()
    tol = tolerance(db)
    wastage_limit = D(get_setting(db, "packaging_wastage_pct", "3"))
    out: list[dict] = []

    # ---------------- inventory
    for it in db.scalars(select(Item).where(Item.active.is_(True))):
        bal = inventory.balance(db, it.id)
        lvl = D(it.reorder_level)
        if lvl > 0 and bal < lvl:
            sev = "high" if bal <= lvl / 2 else "medium"
            out.append(_a("Inventory", "LOW_STOCK", sev, today, f"Low stock: {it.name}",
                          f"{bal.normalize():f} {it.uom} on hand, below the reorder level of {lvl.normalize():f} {it.uom}.",
                          "item", it.code, f"/inventory/ledger?item={it.id}",
                          "Raise a purchase order." if it.item_type != "FINISHED" else "Plan a production run."))
    for o in db.scalars(select(SalesOrder).where(SalesOrder.status == "SUBMITTED")):
        from .sales import stock_check
        chk = stock_check(db, o)
        if not chk["sufficient"]:
            for r in chk["lines"]:
                if r["shortage"] > 0:
                    out.append(_a("Inventory", "INSUFFICIENT_FOR_ORDER", "high", o.order_date,
                                  f"Order {o.number} cannot be fully dispatched",
                                  f"{o.customer.name} wants {r['required'].normalize():f} {r['item']}; only "
                                  f"{r['available'].normalize():f} available. Shortage {r['shortage'].normalize():f}.",
                                  "sales_order", o.number, f"/orders/{o.id}",
                                  f"Produce {r['batches_to_produce']} batch(es), or approve a reduced quantity."))
    for b in db.scalars(select(Batch)):
        bal = inventory.balance(db, b.item_id, batch_id=b.id)
        days = (b.expiry_date - today).days
        if bal > 0 and days <= 15:
            out.append(_a("Inventory", "NEAR_EXPIRY", "high" if days <= 5 else "medium", today,
                          f"Batch {b.batch_no} expires in {days} days",
                          f"{bal.normalize():f} packets of {b.item.name} expire on {b.expiry_date:%d-%m-%Y}.",
                          "batch", b.batch_no, f"/batches/{b.id}", "Dispatch this batch first (FEFO) or offer a scheme."))

    # ---------------- production
    for run in db.scalars(select(ProductionRun).where(ProductionRun.status == "COMPLETED")):
        if run.yield_flagged and D(run.yield_variance_pct) < 0:
            out.append(_a("Production", "LOW_YIELD", "high", run.date, f"Low yield on {run.batch_no}",
                          f"{D(run.actual_output).normalize():f} good packets against {D(run.expected_output).normalize():f} "
                          f"expected ({run.yield_variance_pct}%, tolerance ±{tol}%).",
                          "production_run", run.batch_no, f"/production/runs/{run.id}",
                          "Check frying time, moulding losses and weighing at the packing station."))
        for c in run.consumptions:
            if c.flag == "EXCESS":
                out.append(_a("Production", "EXCESS_CONSUMPTION", "high" if D(c.variance_pct) > 2 * tol else "medium",
                              run.date, f"Excess {c.item.name} on {run.batch_no}",
                              f"Used {D(c.actual_qty).normalize():f} {c.item.uom} against {D(c.planned_qty).normalize():f} "
                              f"planned (+{c.variance_pct}%), costing ₹{(D(c.variance_qty) * D(c.rate)).quantize(D('0.01'))} extra.",
                              "production_run", run.batch_no, f"/production/runs/{run.id}",
                              "Review the issue slip and the BOM standard with the supervisor."))
            if c.item.item_type == "PACKAGING" and D(c.damaged_qty) > 0:
                rate = D(c.damaged_qty) * 100 / D(c.actual_qty)
                if rate > wastage_limit:
                    out.append(_a("Production", "PACKAGING_WASTAGE", "medium", run.date,
                                  f"Packaging wastage on {run.batch_no}",
                                  f"{D(c.damaged_qty).normalize():f} of {D(c.actual_qty).normalize():f} {c.item.name} damaged "
                                  f"({rate:.2f}%, limit {wastage_limit}%).", "production_run", run.batch_no,
                                  f"/production/runs/{run.id}", "Inspect the sealing machine and pouch handling."))

    # ---------------- finance
    high_pct = D(get_setting(db, "high_outstanding_pct", "100"))
    for row in receivables.ageing(db, today):
        if row["overdue"] > 0:
            out.append(_a("Finance", "OVERDUE_INVOICE", "high" if row["age_61-90"] + row["age_90+"] > 0 else "medium",
                          today, f"Overdue: {row['customer']}",
                          f"₹{row['overdue']} is past its due date.", "customer", row["customer"],
                          f"/receivables?customer={row['customer_id']}", "Call the customer and share the statement."))
        limit = row["credit_limit"]
        if limit > 0 and row["outstanding"] > limit * high_pct / 100:
            out.append(_a("Finance", "HIGH_OUTSTANDING", "high", today, f"Credit limit exceeded: {row['customer']}",
                          f"Outstanding ₹{row['outstanding']} exceeds the credit limit of ₹{limit}.", "customer",
                          row["customer"], f"/receivables?customer={row['customer_id']}",
                          "Hold new orders until a payment is received."))
        if row["on_account_advance"] > 0:
            out.append(_a("Finance", "UNALLOCATED_BALANCE", "low", today, f"Unallocated advance: {row['customer']}",
                          f"₹{row['on_account_advance']} received but not matched to any invoice.", "customer",
                          row["customer"], f"/receivables?customer={row['customer_id']}",
                          "Adjust against the next invoice or refund."))
    order = {"high": 0, "medium": 1, "low": 2}
    out.sort(key=lambda a: (order[a["severity"]], a["category"]))
    return out
