"""Purchases of raw and packaging materials (goods receipt into the stock ledger)."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from ..models import Item, Purchase, PurchaseLine, Supplier, User
from . import inventory
from .common import BusinessError, D, audit, money, next_number
from .units import convert


def create_purchase(db: Session, user: User, *, supplier_id: int, on: date, lines: list[dict],
                    supplier_invoice: str | None = None) -> Purchase:
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise BusinessError("Supplier not found", 404)
    if not lines:
        raise BusinessError("A purchase needs at least one line")
    p = Purchase(number=next_number(db, "PUR", on), supplier_id=supplier.id, date=on,
                 supplier_invoice=supplier_invoice, created_by=user.id)
    db.add(p)
    db.flush()
    taxable = tax = D(0)
    for ln in lines:
        item = db.get(Item, ln["item_id"])
        if not item:
            raise BusinessError("Item not found", 404)
        if item.item_type == "FINISHED":
            raise BusinessError("Finished goods are produced, not purchased")
        q, uom, r = D(ln["qty"]), ln.get("uom") or item.uom, D(ln["rate"])
        if q <= 0 or r < 0:
            raise BusinessError("Quantity must be positive and rate non-negative")
        amount = money(q * r)
        gst = D(ln.get("gst_rate", 0))
        line_tax = money(amount * gst / 100)
        p.lines.append(PurchaseLine(item_id=item.id, qty=q, uom=uom, rate=r, amount=amount,
                                    gst_rate=gst, tax=line_tax))
        stock_qty = convert(q, uom, item.uom, item)
        stock_rate = r / convert(1, uom, item.uom, item)
        inventory.receive(db, item, stock_qty, stock_rate, value=amount, movement_type="PURCHASE",
                          source_type="PURCHASE", source_id=p.id, source_ref=p.number, on=on, user=user,
                          remarks=f"From {supplier.name}")
        taxable += amount
        tax += line_tax
    p.taxable, p.tax, p.total = taxable, tax, taxable + tax
    audit(db, user, "CREATE", "purchase", p.id, f"Purchase {p.number} from {supplier.name}: ₹{p.total}",
          p.number, after={"lines": lines, "total": p.total})
    return p
