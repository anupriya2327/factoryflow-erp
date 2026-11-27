"""Sales loop: order -> verification (stock check) -> GST invoice -> dispatch -> credit note.

GST rules used
--------------
* Place of supply = the customer's state. Factory state comes from settings (33 = Tamil Nadu).
* Same state  -> intra-state: CGST = SGST = rate/2 each.
* Other state -> inter-state: IGST = full rate.
* Tax is computed per line, rounded half-up to the paisa; the invoice total is
  rounded to the rupee and the difference is shown as round-off.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (CreditNote, Customer, CustomerPrice, Dispatch, DispatchLine, Invoice, InvoiceLine, Item,
                      SalesOrder, SalesOrderLine, StockMovement, User)
from . import inventory
from .common import ZERO, BusinessError, D, audit, financial_year, get_setting, money, next_number
from .units import to_stock_unit


def price_for(db: Session, customer_id: int, item: Item) -> Decimal:
    cp = db.scalar(select(CustomerPrice).where(CustomerPrice.customer_id == customer_id,
                                               CustomerPrice.item_id == item.id))
    if cp:
        return D(cp.price)
    if item.selling_price is None:
        raise BusinessError(f"{item.name} has no selling price")
    return D(item.selling_price)


# --------------------------------------------------------------------------- tax maths
def supply_type(db: Session, customer: Customer) -> str:
    return "INTRA" if customer.state_code == get_setting(db, "company_state_code", "33") else "INTER"


def tax_line(qty, rate_, gst_rate, kind: str) -> dict:
    taxable = money(D(qty) * D(rate_))
    gst_rate = D(gst_rate)
    if kind == "INTRA":
        half = money(taxable * gst_rate / 2 / 100)
        cgst, sgst, igst = half, half, money(0)
    else:
        cgst, sgst, igst = money(0), money(0), money(taxable * gst_rate / 100)
    return {"taxable": taxable, "cgst": cgst, "sgst": sgst, "igst": igst,
            "total": taxable + cgst + sgst + igst}


def tax_totals(lines: list[dict]) -> dict:
    t = {k: sum((ln[k] for ln in lines), ZERO) for k in ("taxable", "cgst", "sgst", "igst")}
    gross = t["taxable"] + t["cgst"] + t["sgst"] + t["igst"]
    rounded = gross.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    t["round_off"] = rounded - gross
    t["total"] = rounded
    return t


# --------------------------------------------------------------------------- orders
def create_order(db: Session, user: User, *, customer_id: int, lines: list[dict], on: date | None = None,
                 client_uuid: str | None = None, remarks: str | None = None,
                 captured_offline: bool = False) -> SalesOrder:
    if client_uuid:  # offline re-sync: the same order is never created twice
        existing = db.scalar(select(SalesOrder).where(SalesOrder.client_uuid == client_uuid))
        if existing:
            return existing
    customer = db.get(Customer, customer_id)
    if not customer or not customer.active:
        raise BusinessError("Customer not found", 404)
    if user.role == "salesman" and customer.salesman_id not in (None, user.id):
        raise BusinessError("This customer is assigned to another salesman", 403)
    if not lines:
        raise BusinessError("Add at least one product")
    on = on or date.today()
    order = SalesOrder(number=next_number(db, "SO", on), client_uuid=client_uuid, salesman_id=user.id,
                       customer_id=customer.id, order_date=on, remarks=remarks, captured_offline=captured_offline)
    for ln in lines:
        item = db.get(Item, ln["item_id"])
        if not item or item.item_type != "FINISHED":
            raise BusinessError("Only finished products can be ordered")
        uom = ln.get("uom") or item.uom
        q = to_stock_unit(ln["qty"], uom, item)
        if q <= 0:
            raise BusinessError("Quantity must be positive")
        order.lines.append(SalesOrderLine(item_id=item.id, qty=q, entered_qty=D(ln["qty"]), entered_uom=uom,
                                          rate=price_for(db, customer.id, item)))
    db.add(order)
    db.flush()
    audit(db, user, "CREATE", "sales_order", order.id,
          f"Order {order.number} for {customer.name} ({len(order.lines)} line(s))"
          + (" [captured offline]" if captured_offline else ""), order.number,
          after={"lines": [{"item_id": l.item_id, "qty": l.qty, "rate": l.rate} for l in order.lines]})
    return order


def stock_check(db: Session, order: SalesOrder) -> dict:
    """Does finished-goods stock cover the order? Also previews GST and suggests production."""
    from .production import active_bom
    kind = supply_type(db, order.customer)
    rows, tax_lines, ok = [], [], True
    for ln in order.lines:
        on_hand = inventory.balance(db, ln.item_id)
        reserved = inventory.reserved_qty(db, ln.item_id, exclude_order_id=order.id)
        available = on_hand - reserved
        shortage = max(ZERO, D(ln.qty) - available)
        batches_needed = 0
        if shortage > 0:
            ok = False
            try:
                per = D(active_bom(db, ln.item_id).output_qty)
                batches_needed = math.ceil(shortage / per)
            except BusinessError:
                batches_needed = None
        tl = tax_line(ln.qty, ln.rate, ln.item.gst_rate, kind)
        tax_lines.append(tl)
        rows.append({"line_id": ln.id, "item_id": ln.item_id, "item": ln.item.name, "required": ln.qty,
                     "on_hand": on_hand, "reserved_other_orders": reserved, "available": available,
                     "shortage": shortage, "sufficient": shortage == 0, "batches_to_produce": batches_needed,
                     "rate": ln.rate, "gst_rate": ln.item.gst_rate, **tl})
    return {"order_id": order.id, "sufficient": ok, "supply_type": kind,
            "tax_note": "CGST + SGST (intra-state)" if kind == "INTRA" else "IGST (inter-state)",
            "lines": rows, "tax_preview": tax_totals(tax_lines)}


def _snapshot(order: SalesOrder) -> dict:
    return {"status": order.status, "lines": [{"id": l.id, "qty": l.qty, "rate": l.rate} for l in order.lines]}


def edit_order(db: Session, user: User, order: SalesOrder, lines: list[dict], remarks: str | None = None) -> SalesOrder:
    if order.status != "SUBMITTED":
        raise BusinessError("Only submitted orders can be edited")
    before = _snapshot(order)
    by_id = {l.id: l for l in order.lines}
    for ch in lines:
        ln = by_id.get(ch["line_id"])
        if not ln:
            raise BusinessError("Order line not found", 404)
        if "qty" in ch and ch["qty"] is not None:
            if D(ch["qty"]) <= 0:
                raise BusinessError("Quantity must be positive")
            ln.qty = ln.entered_qty = D(ch["qty"])
            ln.entered_uom = ln.item.uom
        if "rate" in ch and ch["rate"] is not None:
            if D(ch["rate"]) < 0:
                raise BusinessError("Rate cannot be negative")
            ln.rate = D(ch["rate"])
    if remarks is not None:
        order.remarks = remarks
    db.flush()
    audit(db, user, "EDIT", "sales_order", order.id, f"Order {order.number} edited by admin", order.number,
          before=before, after=_snapshot(order))
    return order


def approve_order(db: Session, user: User, order: SalesOrder) -> SalesOrder:
    if order.status != "SUBMITTED":
        raise BusinessError(f"Order is {order.status}, not SUBMITTED")
    check = stock_check(db, order)
    if not check["sufficient"]:
        short = ", ".join(f"{r['item']}: short by {r['shortage'].normalize():f}" for r in check["lines"] if r["shortage"] > 0)
        raise BusinessError(f"Insufficient finished-goods stock ({short}). Reduce the quantity or produce more.",
                            409, {"stock_check": check})
    order.status, order.approved_by, order.approved_at = "APPROVED", user.id, datetime.now().replace(microsecond=0)
    audit(db, user, "APPROVE", "sales_order", order.id, f"Order {order.number} approved", order.number)
    return order


def reject_order(db: Session, user: User, order: SalesOrder, reason: str) -> SalesOrder:
    if order.status not in ("SUBMITTED", "APPROVED"):
        raise BusinessError(f"Order is {order.status} and cannot be rejected")
    order.status, order.reject_reason = "REJECTED", reason
    audit(db, user, "REJECT", "sales_order", order.id, f"Order {order.number} rejected: {reason}", order.number)
    return order


# --------------------------------------------------------------------------- invoices
def create_invoice(db: Session, user: User, order: SalesOrder, on: date | None = None) -> Invoice:
    if order.status != "APPROVED":
        raise BusinessError("Approve the order before invoicing")
    on = on or date.today()
    cust = order.customer
    kind = supply_type(db, cust)
    inv = Invoice(number=next_number(db, "INV", on), fy=financial_year(on), order_id=order.id, customer_id=cust.id,
                  date=on, due_date=on + timedelta(days=cust.credit_days), customer_name=cust.name,
                  customer_gstin=cust.gstin, place_of_supply=cust.state_code, supply_type=kind,
                  taxable=ZERO, cgst=ZERO, sgst=ZERO, igst=ZERO, total=ZERO, created_by=user.id)
    calc = []
    for ln in order.lines:
        t = tax_line(ln.qty, ln.rate, ln.item.gst_rate, kind)
        calc.append(t)
        inv.lines.append(InvoiceLine(item_id=ln.item_id, description=ln.item.name, hsn_code=ln.item.hsn_code or "",
                                     qty=ln.qty, rate=ln.rate, gst_rate=ln.item.gst_rate, **t))
    tot = tax_totals(calc)
    for k, v in tot.items():
        setattr(inv, k, v)
    db.add(inv)
    order.status = "INVOICED"
    db.flush()
    audit(db, user, "CREATE", "invoice", inv.id,
          f"Invoice {inv.number} to {cust.name}: taxable ₹{inv.taxable}, CGST ₹{inv.cgst}, SGST ₹{inv.sgst}, "
          f"IGST ₹{inv.igst}, total ₹{inv.total}", inv.number, after=tot)
    return inv


def dispatch_invoice(db: Session, user: User, inv: Invoice, on: date | None = None,
                     vehicle_no: str | None = None) -> Dispatch:
    if inv.status != "POSTED":
        raise BusinessError("Cancelled invoices cannot be dispatched")
    if inv.dispatch_status == "DISPATCHED":
        raise BusinessError("Invoice already dispatched")
    on = on or date.today()
    d = Dispatch(number=next_number(db, "DSP", on), invoice_id=inv.id, date=on, vehicle_no=vehicle_no,
                 created_by=user.id)
    db.add(d)
    db.flush()
    for ln in inv.lines:
        picked = inventory.issue_fefo(db, ln.item, D(ln.qty), movement_type="SALE_DISPATCH", source_type="DISPATCH",
                                      source_id=d.id, source_ref=inv.number, on=on, user=user,
                                      remarks=f"{d.number} to {inv.customer_name}")
        for batch, q in picked:
            d.lines.append(DispatchLine(item_id=ln.item_id, batch_id=batch.id if batch else None, qty=q))
    inv.dispatch_status = "DISPATCHED"
    if inv.order_id:
        db.get(SalesOrder, inv.order_id).status = "DISPATCHED"
    db.flush()
    audit(db, user, "DISPATCH", "invoice", inv.id, f"Dispatch {d.number} against {inv.number}", inv.number,
          after={"batches": [{"batch_id": l.batch_id, "qty": l.qty} for l in d.lines]})
    return d


def cancel_invoice(db: Session, user: User, inv: Invoice, reason: str, on: date | None = None) -> CreditNote:
    """Posted invoices are never deleted: a full-value credit note reverses them."""
    if inv.status != "POSTED":
        raise BusinessError("Invoice is already cancelled")
    on = on or date.today()
    cn = CreditNote(number=next_number(db, "CN", on), invoice_id=inv.id, customer_id=inv.customer_id, date=on,
                    reason=reason, taxable=inv.taxable, cgst=inv.cgst, sgst=inv.sgst, igst=inv.igst,
                    total=inv.total, created_by=user.id)
    db.add(cn)
    db.flush()
    if inv.dispatch_status == "DISPATCHED":  # goods come back to the same batches at the cost they left
        moves = db.scalars(select(StockMovement).where(StockMovement.source_type == "DISPATCH",
                                                       StockMovement.source_ref == inv.number)).all()
        for mv in moves:
            inventory.post(db, item=mv.item, qty=-D(mv.qty), rate=mv.rate, value=-D(mv.value),
                           movement_type="SALES_RETURN", source_type="CREDIT_NOTE", source_id=cn.id,
                           source_ref=cn.number, on=on, user=user, batch_id=mv.batch_id,
                           remarks=f"Return against {inv.number}")
        cn.goods_returned = True
    inv.status = "CANCELLED"
    if inv.order_id:
        db.get(SalesOrder, inv.order_id).status = "CANCELLED"
    audit(db, user, "CANCEL", "invoice", inv.id, f"Invoice {inv.number} cancelled by credit note {cn.number}: {reason}",
          inv.number, before={"status": "POSTED", "total": inv.total}, after={"status": "CANCELLED", "credit_note": cn.number})
    return cn
