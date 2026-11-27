"""Owner dashboard metrics. Every figure is computed from posted documents; formulas:

revenue            = sum(taxable value of invoices dated in the month) - sum(taxable of credit notes in the month)
production volume  = sum(good packets of posted runs in the month)
yield %            = production volume / sum(expected packets) x 100
material wastage   = sum(damaged qty x rate) + sum(max(0, actual - planned) x rate) over the month's runs
cost per packet    = (material + overheads) / good packets, over the month's runs (costing.py)
COGS               = sum(packets invoiced x latest cost per packet of that product)
gross margin %     = (revenue - COGS) / revenue x 100
inventory value    = sum(stock ledger values) per item type (moving weighted average)
receivables        = invoices - credit notes - receipts, all customers
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CreditNote, Customer, Invoice, Item, ProductionRun, SalesOrder, StockMovement
from . import alerts, costing, inventory, receivables
from .common import ZERO, D, money, pct


def month_bounds(d: date) -> tuple[date, date]:
    start = d.replace(day=1)
    nxt = (start + timedelta(days=32)).replace(day=1)
    return start, nxt - timedelta(days=1)


def month_metrics(db: Session, start: date, end: date) -> dict:
    invs = [i for i in db.scalars(select(Invoice)) if start <= i.date <= end]
    cns = [c for c in db.scalars(select(CreditNote)) if start <= c.date <= end]
    revenue = sum((D(i.taxable) for i in invs), ZERO) - sum((D(c.taxable) for c in cns), ZERO)
    runs = [r for r in db.scalars(select(ProductionRun).where(ProductionRun.status == "COMPLETED")) if start <= r.date <= end]
    good = sum((D(r.actual_output) for r in runs), ZERO)
    expected = sum((D(r.expected_output) for r in runs), ZERO)
    wastage = ZERO
    for r in runs:
        for c in r.consumptions:
            wastage += D(c.damaged_qty) * D(c.rate) + max(ZERO, D(c.variance_qty)) * D(c.rate)
    total_cost = sum((D(costing.run_cost(db, r)["total_cost"]) for r in runs), ZERO)
    cogs = ZERO
    sold = ZERO
    for i in invs:
        if i.status != "POSTED":
            continue
        for l in i.lines:
            cpp = costing.latest_cost_per_packet(db, l.item_id) or ZERO
            cogs += D(l.qty) * cpp
            sold += D(l.qty)
    return {"revenue": money(revenue), "invoices": len(invs), "packets_sold": sold,
            "production_volume": good, "expected_volume": expected,
            "yield_pct": pct(good, expected) if expected else ZERO, "material_wastage": money(wastage),
            "cost_per_packet": money(total_cost / good) if good else ZERO, "cogs": money(cogs),
            "gross_margin": money(revenue - cogs), "gross_margin_pct": pct(revenue - cogs, revenue) if revenue else ZERO,
            "runs": len(runs)}


def dashboard(db: Session, today: date | None = None) -> dict:
    today = today or date.today()
    m_start, m_end = month_bounds(today)
    p_start, p_end = month_bounds(m_start - timedelta(days=1))
    cur, prev = month_metrics(db, m_start, m_end), month_metrics(db, p_start, p_end)
    mom = {k: {"current": cur[k], "previous": prev[k],
               "change_pct": pct(D(cur[k]) - D(prev[k]), prev[k]) if D(prev[k]) else None}
           for k in ("revenue", "production_volume", "yield_pct", "material_wastage", "cost_per_packet",
                     "gross_margin_pct", "packets_sold")}

    inv_value = defaultdict(lambda: ZERO)
    stock_rows = []
    for it in db.scalars(select(Item).where(Item.active.is_(True)).order_by(Item.item_type, Item.name)):
        bal = inventory.balance(db, it.id)
        val = inventory.stock_value(db, it.id)
        inv_value[it.item_type] += val
        stock_rows.append({"item_id": it.id, "code": it.code, "name": it.name, "type": it.item_type, "uom": it.uom,
                           "balance": bal, "reorder_level": it.reorder_level, "value": money(val),
                           "low": D(it.reorder_level) > 0 and bal < D(it.reorder_level)})

    receivable = sum((r["outstanding"] for r in receivables.ageing(db, today)), ZERO)
    orders_today = [o for o in db.scalars(select(SalesOrder)) if o.order_date == today]
    pending = db.scalars(select(SalesOrder).where(SalesOrder.status == "SUBMITTED")).all()

    daily = []
    for n in range((today - p_start).days, -1, -1):  # previous month start to today
        d = today - timedelta(days=n)
        daily.append({"date": d, "sales": money(sum((D(i.taxable) for i in db.scalars(select(Invoice).where(Invoice.date == d))), ZERO)),
                      "production": sum((D(r.actual_output) for r in db.scalars(select(ProductionRun).where(
                          ProductionRun.date == d, ProductionRun.status == "COMPLETED"))), ZERO)})
    al = alerts.compute(db, today)
    return {
        "as_of": today, "month": f"{m_start:%B %Y}", "previous_month": f"{p_start:%B %Y}",
        "kpis": {**cur, "orders_today": len(orders_today), "pending_orders": len(pending),
                 "receivables": money(receivable),
                 "inventory_value": {k: money(v) for k, v in inv_value.items()},
                 "inventory_value_total": money(sum(inv_value.values(), ZERO))},
        "month_on_month": mom, "stock": stock_rows, "daily": daily,
        "product_costs": costing.product_costs(db, m_start, m_end),
        "alerts": {"total": len(al), "high": sum(1 for a in al if a["severity"] == "high"), "top": al[:6]},
    }


def salesman_summary(db: Session, user_id: int) -> dict:
    orders = db.scalars(select(SalesOrder).where(SalesOrder.salesman_id == user_id)).all()
    by_customer = defaultdict(lambda: {"orders": 0, "packets": ZERO, "value": ZERO})
    for o in orders:
        if o.status in ("REJECTED", "CANCELLED"):
            continue
        a = by_customer[o.customer.name]
        a["orders"] += 1
        for l in o.lines:
            a["packets"] += D(l.qty)
            a["value"] += money(D(l.qty) * D(l.rate))
    by_status = defaultdict(int)
    for o in orders:
        by_status[o.status] += 1
    return {"orders": len(orders), "by_status": by_status,
            "customers": [{"customer": k, **v} for k, v in sorted(by_customer.items())]}
