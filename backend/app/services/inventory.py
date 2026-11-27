"""Ledger-based inventory.

Balances are always computed from ``stock_movements``; nothing stores a
running quantity that could be overwritten. Valuation uses the perpetual
(moving) weighted-average method: every issue is valued at
total value on hand / total quantity on hand at the moment of issue.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Batch, Item, SalesOrder, SalesOrderLine, StockMovement, User
from .common import ZERO, BusinessError, D, money, qty as q3, rate as r4


def _sum(db: Session, col, *where) -> Decimal:
    # Dec values are TEXT on SQLite, so aggregate in Python to stay exact.
    return sum((D(v) for v in db.scalars(select(col).where(*where))), ZERO)


def balance(db: Session, item_id: int, as_of: date | None = None, batch_id: int | None = None,
            before: date | None = None) -> Decimal:
    where = [StockMovement.item_id == item_id]
    if as_of:
        where.append(StockMovement.date <= as_of)
    if before:
        where.append(StockMovement.date < before)
    if batch_id is not None:
        where.append(StockMovement.batch_id == batch_id)
    return _sum(db, StockMovement.qty, *where)


def stock_value(db: Session, item_id: int, as_of: date | None = None) -> Decimal:
    where = [StockMovement.item_id == item_id]
    if as_of:
        where.append(StockMovement.date <= as_of)
    return _sum(db, StockMovement.value, *where)


def average_rate(db: Session, item_id: int) -> Decimal:
    q = balance(db, item_id)
    if q <= 0:
        last = db.scalars(select(StockMovement.rate).where(StockMovement.item_id == item_id,
                                                           StockMovement.qty > 0)
                          .order_by(StockMovement.id.desc())).first()
        return D(last) if last is not None else ZERO
    return r4(stock_value(db, item_id) / q)


def post(db: Session, *, item: Item, qty: Decimal, rate: Decimal, value: Decimal | None = None,
         movement_type: str, source_type: str, source_id: int | None, source_ref: str,
         on: date, user: User | None = None, batch_id: int | None = None,
         remarks: str | None = None) -> StockMovement:
    """Write one ledger line. Refuses to take any balance below zero."""
    qty = q3(qty)
    if qty < 0:
        avail = balance(db, item.id)
        if avail + qty < 0:
            raise BusinessError(
                f"Insufficient stock of {item.name}: available {avail.normalize():f} {item.uom}, "
                f"required {(-qty).normalize():f} {item.uom}", 409,
                {"item": item.name, "available": str(avail), "required": str(-qty)})
        if batch_id is not None:
            bavail = balance(db, item.id, batch_id=batch_id)
            if bavail + qty < 0:
                raise BusinessError(f"Batch has only {bavail} {item.uom} of {item.name}", 409)
    if value is None:
        value = money(qty * D(rate))
    mv = StockMovement(date=on, item_id=item.id, batch_id=batch_id, qty=qty, rate=r4(rate),
                       value=money(value), movement_type=movement_type, source_type=source_type,
                       source_id=source_id, source_ref=source_ref, remarks=remarks,
                       created_by=user.id if user else None)
    db.add(mv)
    db.flush()
    return mv


def receive(db: Session, item: Item, quantity, rate, **kw) -> StockMovement:
    if D(quantity) <= 0:
        raise BusinessError("Receipt quantity must be positive")
    return post(db, item=item, qty=D(quantity), rate=D(rate), **kw)


def issue(db: Session, item: Item, quantity, **kw) -> StockMovement:
    """Issue stock at the current weighted-average rate.

    If the issue empties the item, it takes exactly the remaining value so that
    no rounding residue is left on a zero balance.
    """
    quantity = q3(quantity)
    if quantity <= 0:
        raise BusinessError("Issue quantity must be positive")
    on_hand = balance(db, item.id)
    rate = average_rate(db, item.id)
    value = None
    if on_hand == quantity:
        value = -stock_value(db, item.id)
    return post(db, item=item, qty=-quantity, rate=rate, value=value, **kw)


# --------------------------------------------------------------------------- finished goods
def batch_balances(db: Session, item_id: int) -> list[tuple[Batch, Decimal]]:
    """Batches with stock, first-expiry-first-out order."""
    out = []
    batches = db.scalars(select(Batch).where(Batch.item_id == item_id)
                         .order_by(Batch.expiry_date, Batch.mfg_date, Batch.id)).all()
    for b in batches:
        bal = balance(db, item_id, batch_id=b.id)
        if bal > 0:
            out.append((b, bal))
    return out


def reserved_qty(db: Session, item_id: int, exclude_order_id: int | None = None) -> Decimal:
    """Packets committed to approved/invoiced orders that have not been dispatched yet."""
    stmt = (select(SalesOrderLine.qty).join(SalesOrder)
            .where(SalesOrderLine.item_id == item_id, SalesOrder.status.in_(["APPROVED", "INVOICED"])))
    if exclude_order_id:
        stmt = stmt.where(SalesOrder.id != exclude_order_id)
    return sum((D(v) for v in db.scalars(stmt)), ZERO)


def available_qty(db: Session, item_id: int, exclude_order_id: int | None = None) -> Decimal:
    return balance(db, item_id) - reserved_qty(db, item_id, exclude_order_id)


def issue_fefo(db: Session, item: Item, quantity: Decimal, **kw) -> list[tuple[Batch | None, Decimal]]:
    """Dispatch finished goods batch by batch, earliest expiry first."""
    remaining = q3(quantity)
    total = balance(db, item.id)
    if total < remaining:
        raise BusinessError(f"Insufficient stock of {item.name}: available {total.normalize():f}, "
                            f"required {remaining.normalize():f}", 409)
    rate = average_rate(db, item.id)
    picked: list[tuple[Batch | None, Decimal]] = []
    for b, bal in batch_balances(db, item.id):
        if remaining <= 0:
            break
        take = min(bal, remaining)
        post(db, item=item, qty=-take, rate=rate, batch_id=b.id, **kw)
        picked.append((b, take))
        remaining -= take
    if remaining > 0:  # stock without batch (should not happen with seeded data)
        post(db, item=item, qty=-remaining, rate=rate, **kw)
        picked.append((None, remaining))
    return picked
