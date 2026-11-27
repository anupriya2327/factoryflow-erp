"""Section 5 benchmark: the nine steps, and live checks of every expected result.

Each step calls the same service functions as the API, as the user who would do it in
the factory. ``checks`` reads the current database and compares it with the expected
figures in the problem statement; nothing here writes the expected numbers anywhere.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Customer, Invoice, Item, ProductionRun, SalesOrder, Supplier, User
from .services import costing, inventory, production, purchasing, receivables, sales
from .services.common import D, get_setting, set_setting

STEPS = {
    1: "Record a purchase of 60 kg flour at ₹45/kg",
    2: "Start a Murukku 200 g run: issue 40 kg flour, 10.5 L oil, 1.2 kg spice mix",
    3: "Record output: 188 good packets, 6 pouches damaged, 9 cartons used",
    4: "Salesman A orders 150 packets for Retailer A (Tamil Nadu)",
    5: "Admin approves, raises the GST invoice (CGST + SGST) and dispatches",
    6: "Salesman B orders 120 packets for Distributor B (Karnataka): stock check",
    7: "Record a payment of ₹4,000 from Retailer A",
    8: "Add labour ₹1,200 and gas/power ₹600 to the run; show cost per packet",
    9: "Generate the month's reports",
}


def _u(db, username) -> User:
    return db.scalar(select(User).where(User.username == username))


def _item(db, code) -> Item:
    return db.scalar(select(Item).where(Item.code == code))


def _cust(db, code) -> Customer:
    return db.scalar(select(Customer).where(Customer.code == code))


def _run(db) -> ProductionRun | None:
    return db.scalars(select(ProductionRun).where(ProductionRun.product_id == _item(db, "MUR200").id)
                      .order_by(ProductionRun.id.desc())).first()


def _order(db, cust_code) -> SalesOrder | None:
    return db.scalars(select(SalesOrder).where(SalesOrder.customer_id == _cust(db, cust_code).id)
                      .order_by(SalesOrder.id.desc())).first()


def done_steps(db) -> list[int]:
    """Which steps are already reflected in the database, however they were entered (screen or guide)."""
    from .models import Dispatch, OverheadEntry, Payment, PurchaseLine
    done = []
    flour = _item(db, "FLOUR")
    if flour and db.scalar(select(PurchaseLine.id).where(PurchaseLine.item_id == flour.id).limit(1)):
        done.append(1)
    run = _run(db)
    if run:
        done.append(2)
        if run.status == "COMPLETED":
            done.append(3)
    if _order(db, "RET-A"):
        done.append(4)
        inv = db.scalar(select(Invoice).where(Invoice.order_id == _order(db, "RET-A").id))
        if inv and db.scalar(select(Dispatch.id).where(Dispatch.invoice_id == inv.id)):
            done.append(5)
    if _order(db, "DIST-B"):
        done.append(6)
    if db.scalar(select(Payment.id).where(Payment.customer_id == _cust(db, "RET-A").id).limit(1)):
        done.append(7)
    if run and db.scalar(select(OverheadEntry.id).where(OverheadEntry.run_id == run.id).limit(1)):
        done.append(8)
    if 8 in done and get_setting(db, "benchmark_reports_viewed", "") == "yes":
        done.append(9)
    return done


def run_step(db: Session, n: int, on: date | None = None) -> dict:
    on = on or date.today()
    done = done_steps(db)
    if n in done:
        return {"step": n, "status": "already done"}
    if n > 1 and (n - 1) not in done:
        raise ValueError(f"Run step {n - 1} first")
    result: dict = {"step": n, "title": STEPS[n]}
    if n == 1:
        p = purchasing.create_purchase(db, _u(db, "production"), on=on, supplier_invoice="SLF/BENCH-1",
                                       supplier_id=db.scalar(select(Supplier).where(Supplier.code == "SUP-FLOUR")).id,
                                       lines=[{"item_id": _item(db, "FLOUR").id, "qty": 60, "uom": "kg", "rate": 45}])
        result["document"] = p.number
    elif n == 2:
        r = production.start_run(db, _u(db, "production"), product_id=_item(db, "MUR200").id, on=on, batches=1,
                                  issues=[{"item_id": _item(db, "FLOUR").id, "used_qty": 40, "uom": "kg"},
                                          {"item_id": _item(db, "OIL").id, "used_qty": "10.5", "uom": "l"},
                                          {"item_id": _item(db, "SPICE").id, "used_qty": "1.2", "uom": "kg"}])
        result["document"] = r.batch_no
    elif n == 3:
        r = production.complete_run(db, _u(db, "production"), _run(db), actual_output=188, on=on,
                                    issues=[{"item_id": _item(db, "POUCH200").id, "used_qty": 188, "damaged_qty": 6},
                                            {"item_id": _item(db, "CARTON20").id, "used_qty": 9}])
        result["document"] = r.batch_no
    elif n == 4:
        o = sales.create_order(db, _u(db, "salesman.a"), customer_id=_cust(db, "RET-A").id, on=on,
                               lines=[{"item_id": _item(db, "MUR200").id, "qty": 150, "uom": "pkt"}])
        result["document"] = o.number
    elif n == 5:
        admin = _u(db, "admin")
        o = _order(db, "RET-A")
        sales.approve_order(db, admin, o)
        inv = sales.create_invoice(db, admin, o, on=on)
        d = sales.dispatch_invoice(db, admin, inv, on=on, vehicle_no="TN45 AB 1234")
        result["document"] = f"{inv.number} / {d.number}"
    elif n == 6:
        o = sales.create_order(db, _u(db, "salesman.b"), customer_id=_cust(db, "DIST-B").id, on=on,
                               lines=[{"item_id": _item(db, "MUR200").id, "qty": 120, "uom": "pkt"}])
        chk = sales.stock_check(db, o)
        result["document"] = o.number
        result["stock_check"] = chk
    elif n == 7:
        p = receivables.record_payment(db, _u(db, "admin"), customer_id=_cust(db, "RET-A").id, amount=4000, on=on,
                                       mode="NEFT", reference="NEFT-DEMO-4000")
        result["document"] = p.number
    elif n == 8:
        run = _run(db)
        production.add_overhead(db, _u(db, "production"), category="LABOUR", amount=1200, on=on, run_id=run.id)
        production.add_overhead(db, _u(db, "production"), category="GAS_POWER", amount=600, on=on, run_id=run.id)
        result["document"] = run.batch_no
        result["cost"] = costing.run_cost(db, run)
    elif n == 9:
        result["document"] = "Reports > choose any report, this month"
    if n == 9:
        set_setting(db, "benchmark_reports_viewed", "yes")
    db.flush()
    return result


def run_all(db: Session, on: date | None = None) -> None:
    for n in range(1, 10):
        run_step(db, n, on)


def checks(db: Session) -> list[dict]:
    """Compare the live database with section 5's expected results."""
    bal = lambda code: inventory.balance(db, _item(db, code).id)
    rows = []

    def add(name, expected, actual, ok, note=""):
        rows.append({"check": name, "expected": expected, "actual": actual, "pass": bool(ok), "note": note})

    run = _run(db)
    add("Flour closing balance", "120 kg (100 + 60 - 40)", f"{bal('FLOUR').normalize():f} kg", bal("FLOUR") == 120)
    add("Oil closing balance", "19.5 L", f"{bal('OIL').normalize():f} L", bal("OIL") == D("19.5"))
    add("Spice mix closing balance", "3.8 kg", f"{bal('SPICE').normalize():f} kg", bal("SPICE") == D("3.8"))
    add("Pouches closing balance", "306 (188 used + 6 damaged)", f"{bal('POUCH200').normalize():f}", bal("POUCH200") == 306)
    add("Cartons closing balance", "21", f"{bal('CARTON20').normalize():f}", bal("CARTON20") == 21)
    fg = _item(db, "MUR200")
    fg_after_run = None
    if run and run.status == "COMPLETED":
        from .models import StockMovement
        out_mv = db.scalar(select(StockMovement).where(StockMovement.source_type == "PRODUCTION",
                                                       StockMovement.source_id == run.id,
                                                       StockMovement.item_id == fg.id))
        fg_after_run = sum((D(m.qty) for m in db.scalars(select(StockMovement).where(
            StockMovement.item_id == fg.id, StockMovement.id <= out_mv.id))), D(0)) if out_mv else None
    add("Finished goods after run", "238 packets (50 + 188)",
        f"{fg_after_run.normalize():f}" if fg_after_run is not None else "run not completed", fg_after_run == 238)
    add("Finished goods after Retailer A dispatch", "88 packets", f"{bal('MUR200').normalize():f}", bal("MUR200") == 88)
    yv = D(run.yield_variance_pct) if run and run.status == "COMPLETED" else None
    add("Yield variance", "188 vs 200, -6%, flagged",
        f"{run.actual_output.normalize():f} vs {run.expected_output.normalize():f}, {yv}%, "
        f"{'flagged' if run.yield_flagged else 'not flagged'}" if yv is not None else "run not completed",
        yv == D(-6) and run.yield_flagged)
    oil_c = next((c for c in run.consumptions if c.item.code == "OIL"), None) if run else None
    add("Oil consumption variance", "+5%, flagged",
        f"{oil_c.variance_pct}% ({oil_c.flag})" if oil_c and run.status == "COMPLETED" else "run not completed",
        oil_c is not None and D(oil_c.variance_pct) == 5 and oil_c.flag == "EXCESS")
    inv = db.scalars(select(Invoice).where(Invoice.customer_id == _cust(db, "RET-A").id).order_by(Invoice.id.desc())).first()
    add("Retailer A invoice", "₹7,500 taxable + ₹187.50 CGST + ₹187.50 SGST = ₹7,875",
        f"₹{inv.taxable} + ₹{inv.cgst} CGST + ₹{inv.sgst} SGST = ₹{inv.total}" if inv else "not invoiced",
        inv is not None and (inv.taxable, inv.cgst, inv.sgst, inv.igst, inv.total)
        == (D(7500), D("187.50"), D("187.50"), D(0), D(7875)))
    out = receivables.customer_outstanding(db, _cust(db, "RET-A").id)["outstanding"]
    add("Retailer A outstanding", "₹3,875", f"₹{out}", out == D(3875))
    ob = _order(db, "DIST-B")
    if ob:
        chk = sales.stock_check(db, ob)
        short = chk["lines"][0]["shortage"]
        add("Distributor B order", "Shortage of 32 packets flagged; IGST applies if invoiced",
            f"shortage {short.normalize():f}, {'flagged' if not chk['sufficient'] else 'not flagged'}; "
            f"{chk['tax_note']}: IGST ₹{chk['tax_preview']['igst']} on ₹{chk['tax_preview']['taxable']}"
            + ("" if ob.status == "SUBMITTED" else f" (order now {ob.status})"),
            ob.status != "SUBMITTED" or (short == 32 and not chk["sufficient"] and chk["supply_type"] == "INTER"))
    else:
        add("Distributor B order", "Shortage of 32 packets flagged; IGST applies if invoiced", "not placed", False)
    if run and run.status == "COMPLETED":
        c = costing.run_cost(db, run)
        add("Material cost of the run", "₹4,055 (flour at weighted average ₹43.125/kg)", f"₹{c['material_cost']}",
            c["material_cost"] == D(4055))
        add("Overheads of the run", "₹1,800", f"₹{c['overhead_cost']}", c["overhead_cost"] == D(1800))
        add("Cost per packet", "≈ ₹31.14 (₹5,855 / 188), moving weighted average, overheads charged to the run",
            f"₹{c['cost_per_packet_rounded']} (total ₹{c['total_cost']} / {c['good_output'].normalize():f}); "
            f"margin ₹{c['margin_per_packet']} ({c['margin_pct']}%)", c["cost_per_packet_rounded"] == D("31.14"))
    return rows
