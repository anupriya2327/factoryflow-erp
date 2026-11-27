"""Payments, allocation to invoices, outstanding balances and ageing.

Customer outstanding = sum(invoice totals) - sum(credit notes) - sum(payments).
Payments are allocated to the invoice named on the receipt, otherwise to the
oldest open invoices first (FIFO). Any excess stays on account as an advance.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CreditNote, Customer, Invoice, Payment, PaymentAllocation, User
from .common import ZERO, BusinessError, D, audit, money, next_number


def invoice_balance(db: Session, inv: Invoice) -> dict:
    paid = sum((D(a) for a in db.scalars(select(PaymentAllocation.amount).where(PaymentAllocation.invoice_id == inv.id))), ZERO)
    credited = sum((D(a) for a in db.scalars(select(CreditNote.total).where(CreditNote.invoice_id == inv.id))), ZERO)
    return {"total": D(inv.total), "paid": paid, "credited": credited, "balance": D(inv.total) - paid - credited}


def open_invoices(db: Session, customer_id: int) -> list[tuple[Invoice, dict]]:
    out = []
    for inv in db.scalars(select(Invoice).where(Invoice.customer_id == customer_id)
                          .order_by(Invoice.date, Invoice.id)):
        b = invoice_balance(db, inv)
        if b["balance"] > 0:
            out.append((inv, b))
    return out


def record_payment(db: Session, user: User, *, customer_id: int, amount, on: date, mode: str = "UPI",
                   reference: str | None = None, invoice_id: int | None = None) -> Payment:
    cust = db.get(Customer, customer_id)
    if not cust:
        raise BusinessError("Customer not found", 404)
    amount = money(amount)
    if amount <= 0:
        raise BusinessError("Payment amount must be positive")
    pay = Payment(number=next_number(db, "RCPT", on), customer_id=cust.id, date=on, amount=amount,
                  mode=mode, reference=reference, created_by=user.id)
    db.add(pay)
    db.flush()
    remaining = amount
    targets = open_invoices(db, cust.id)
    if invoice_id:
        targets.sort(key=lambda t: 0 if t[0].id == invoice_id else 1)
        if not any(t[0].id == invoice_id for t in targets):
            raise BusinessError("That invoice has no balance due for this customer")
    for inv, b in targets:
        if remaining <= 0:
            break
        take = min(remaining, b["balance"])
        pay.allocations.append(PaymentAllocation(invoice_id=inv.id, amount=take))
        remaining -= take
    db.flush()
    audit(db, user, "CREATE", "payment", pay.id,
          f"Receipt {pay.number}: ₹{amount} from {cust.name} ({mode})"
          + (f", ₹{remaining} on account" if remaining > 0 else ""), pay.number,
          after={"allocations": [{"invoice_id": a.invoice_id, "amount": a.amount} for a in pay.allocations]})
    return pay


def customer_outstanding(db: Session, customer_id: int, as_of: date | None = None) -> dict:
    def s(col, model, datecol):
        stmt = select(col).where(model.customer_id == customer_id)
        if as_of:
            stmt = stmt.where(datecol <= as_of)
        return sum((D(v) for v in db.scalars(stmt)), ZERO)
    invoiced = s(Invoice.total, Invoice, Invoice.date)
    credited = s(CreditNote.total, CreditNote, CreditNote.date)
    received = s(Payment.amount, Payment, Payment.date)
    return {"invoiced": invoiced, "credited": credited, "received": received,
            "outstanding": invoiced - credited - received}


BUCKETS = (("0-30", 0, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("90+", 91, 10**6))


def ageing(db: Session, as_of: date | None = None) -> list[dict]:
    """Outstanding by customer with ageing by invoice date."""
    as_of = as_of or date.today()
    rows = []
    for cust in db.scalars(select(Customer).order_by(Customer.name)):
        o = customer_outstanding(db, cust.id, as_of)
        buckets = {b[0]: ZERO for b in BUCKETS}
        overdue = ZERO
        for inv, b in open_invoices(db, cust.id):
            if inv.date > as_of:
                continue
            age = (as_of - inv.date).days
            for name, lo, hi in BUCKETS:
                if lo <= age <= hi:
                    buckets[name] += b["balance"]
            if as_of > inv.due_date:
                overdue += b["balance"]
        if o["invoiced"] == 0 and o["received"] == 0:
            continue
        advance = min(ZERO, o["outstanding"])
        rows.append({"customer_id": cust.id, "customer": cust.name, "state": cust.state_name,
                     **o, **{f"age_{k}": v for k, v in buckets.items()}, "overdue": overdue,
                     "on_account_advance": -advance, "credit_limit": D(cust.credit_limit)})
    return rows
