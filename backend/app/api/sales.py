"""Orders, invoices (with PDF + share link), dispatch, credit notes, payments, receivables."""
from __future__ import annotations

import hashlib
import hmac
from datetime import date
from datetime import date as Date
from decimal import Decimal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CreditNote, Customer, Dispatch, Invoice, Payment, SalesOrder, User
from ..security import MANAGE_SALES, READ_ACCOUNTS, SECRET_KEY, current_user, require
from ..services import exports, receivables, sales
from ..services.common import get_setting
from .common import get_or_404, obj, parse_date

router = APIRouter(prefix="/api", tags=["sales & receivables"])


# --------------------------------------------------------------------------- orders
def order_out(o: SalesOrder) -> dict:
    lines = [{**obj(l, "id", "item_id", "qty", "entered_qty", "entered_uom", "rate"), "item": l.item.name,
              "amount": (Decimal(l.qty) * Decimal(l.rate)).quantize(Decimal("0.01"))} for l in o.lines]
    return {**obj(o, "id", "number", "client_uuid", "order_date", "status", "remarks", "reject_reason",
                  "captured_offline", "approved_at", "created_at"),
            "customer_id": o.customer_id, "customer": o.customer.name, "customer_state": o.customer.state_name,
            "salesman": o.salesman.full_name, "salesman_id": o.salesman_id, "lines": lines,
            "value": sum((l["amount"] for l in lines), Decimal(0)), "invoice": None}


def _visible(user: User, o: SalesOrder):
    if user.role == "salesman" and o.salesman_id != user.id:
        raise HTTPException(403, "Not your order")


class OrderLineIn(BaseModel):
    item_id: int
    qty: Decimal
    uom: str | None = None


class OrderIn(BaseModel):
    customer_id: int
    lines: list[OrderLineIn]
    remarks: str | None = None
    client_uuid: str | None = None
    captured_offline: bool = False
    order_date: Date | None = None


@router.get("/orders")
def orders(status: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = select(SalesOrder).order_by(SalesOrder.id.desc())
    if user.role == "salesman":
        stmt = stmt.where(SalesOrder.salesman_id == user.id)
    elif user.role == "production":
        raise HTTPException(403, "Production does not handle orders")
    if status:
        stmt = stmt.where(SalesOrder.status == status.upper())
    rows = []
    for o in db.scalars(stmt):
        d = order_out(o)
        inv = db.scalar(select(Invoice).where(Invoice.order_id == o.id))
        d["invoice"] = {"id": inv.id, "number": inv.number, "total": inv.total} if inv else None
        rows.append(d)
    return rows


@router.post("/orders")
def create_order(body: OrderIn, db: Session = Depends(get_db), user: User = Depends(require("salesman", "admin", "owner"))):
    o = sales.create_order(db, user, customer_id=body.customer_id, lines=[l.model_dump() for l in body.lines],
                           on=body.order_date, client_uuid=body.client_uuid, remarks=body.remarks,
                           captured_offline=body.captured_offline)
    db.commit()
    return order_out(o)


@router.get("/orders/{oid}")
def order_detail(oid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    o = get_or_404(db, SalesOrder, oid)
    _visible(user, o)
    d = order_out(o)
    inv = db.scalar(select(Invoice).where(Invoice.order_id == o.id))
    d["invoice"] = {"id": inv.id, "number": inv.number, "total": inv.total} if inv else None
    if user.role in ("admin", "owner", "auditor"):
        d["stock_check"] = sales.stock_check(db, o)
    return d


class OrderEditLine(BaseModel):
    line_id: int
    qty: Decimal | None = None
    rate: Decimal | None = None


class OrderEdit(BaseModel):
    lines: list[OrderEditLine]
    remarks: str | None = None


@router.put("/orders/{oid}")
def edit_order(oid: int, body: OrderEdit, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    o = sales.edit_order(db, user, get_or_404(db, SalesOrder, oid), [l.model_dump() for l in body.lines], body.remarks)
    db.commit()
    return order_detail(oid, db, user)


@router.post("/orders/{oid}/approve")
def approve(oid: int, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    sales.approve_order(db, user, get_or_404(db, SalesOrder, oid))
    db.commit()
    return order_detail(oid, db, user)


@router.post("/orders/{oid}/reject")
def reject(oid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    sales.reject_order(db, user, get_or_404(db, SalesOrder, oid), body.get("reason") or "Not specified")
    db.commit()
    return order_detail(oid, db, user)


@router.post("/orders/{oid}/invoice")
def invoice_order(oid: int, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    inv = sales.create_invoice(db, user, get_or_404(db, SalesOrder, oid))
    db.commit()
    return invoice_out(db, inv)


@router.post("/orders/{oid}/approve-and-invoice")
def approve_and_invoice(oid: int, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    o = get_or_404(db, SalesOrder, oid)
    sales.approve_order(db, user, o)
    inv = sales.create_invoice(db, user, o)
    db.commit()
    return invoice_out(db, inv)


# --------------------------------------------------------------------------- invoices
def share_sig(number: str) -> str:
    return hmac.new(SECRET_KEY.encode(), number.encode(), hashlib.sha256).hexdigest()[:24]


def invoice_out(db, inv: Invoice) -> dict:
    bal = receivables.invoice_balance(db, inv)
    cn = db.scalar(select(CreditNote).where(CreditNote.invoice_id == inv.id))
    disp = db.scalar(select(Dispatch).where(Dispatch.invoice_id == inv.id))
    return {**obj(inv, "id", "number", "fy", "order_id", "customer_id", "date", "due_date", "customer_name",
                  "customer_gstin", "place_of_supply", "supply_type", "taxable", "cgst", "sgst", "igst", "round_off",
                  "total", "status", "dispatch_status", "created_at"),
            "paid": bal["paid"], "credited": bal["credited"], "balance": bal["balance"],
            "credit_note": cn.number if cn else None,
            "dispatch": {"number": disp.number, "date": disp.date, "vehicle_no": disp.vehicle_no,
                         "batches": [{"batch": l.batch.batch_no if l.batch else None, "batch_id": l.batch_id, "qty": l.qty}
                                     for l in disp.lines]} if disp else None,
            "lines": [obj(l, "id", "item_id", "description", "hsn_code", "qty", "rate", "taxable", "gst_rate", "cgst",
                          "sgst", "igst", "total") for l in inv.lines]}


@router.get("/invoices")
def invoices(customer_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(require(*READ_ACCOUNTS))):
    stmt = select(Invoice).order_by(Invoice.date.desc(), Invoice.id.desc())
    if customer_id:
        stmt = stmt.where(Invoice.customer_id == customer_id)
    return [invoice_out(db, i) for i in db.scalars(stmt)]


@router.get("/invoices/{iid}")
def invoice_detail(iid: int, db: Session = Depends(get_db), user: User = Depends(require(*READ_ACCOUNTS))):
    return invoice_out(db, get_or_404(db, Invoice, iid))


def _company(db) -> dict:
    return {"name": get_setting(db, "company_name"), "address": get_setting(db, "company_address"),
            "gstin": get_setting(db, "company_gstin"), "state": get_setting(db, "company_state"),
            "state_code": get_setting(db, "company_state_code")}


def _pdf(db, inv: Invoice) -> Response:
    cn = db.scalar(select(CreditNote).where(CreditNote.invoice_id == inv.id))
    data = exports.invoice_pdf(inv, _company(db), cn)
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{inv.number.replace("/", "-")}.pdf"'})


@router.get("/invoices/{iid}/pdf")
def invoice_pdf(iid: int, db: Session = Depends(get_db), user: User = Depends(require(*READ_ACCOUNTS))):
    return _pdf(db, get_or_404(db, Invoice, iid))


@router.get("/public/invoices/{iid}/pdf")
def public_invoice_pdf(iid: int, sig: str, db: Session = Depends(get_db)):
    """Signed link for sharing one invoice with the customer (WhatsApp / email) without a login."""
    inv = get_or_404(db, Invoice, iid)
    if not hmac.compare_digest(sig, share_sig(inv.number)):
        raise HTTPException(403, "Invalid link")
    return _pdf(db, inv)


@router.get("/invoices/{iid}/share")
def share(iid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    inv = get_or_404(db, Invoice, iid)
    link = str(request.base_url).rstrip("/") + f"/api/public/invoices/{inv.id}/pdf?sig={share_sig(inv.number)}"
    text = (f"Dear {inv.customer_name}, please find invoice {inv.number} dated {inv.date:%d-%m-%Y} for "
            f"Rs. {inv.total} from {get_setting(db, 'company_name')}: {link}")
    phone = "91" + (inv.customer.phone or "") if inv.customer.phone else ""
    return {"link": link, "whatsapp": f"https://wa.me/{phone}?text={quote(text)}",
            "email": f"mailto:{inv.customer.email or ''}?subject={quote('Invoice ' + inv.number)}&body={quote(text)}"}


class DispatchIn(BaseModel):
    vehicle_no: str | None = None
    date: Date | None = None


@router.post("/invoices/{iid}/dispatch")
def dispatch(iid: int, body: DispatchIn, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    inv = get_or_404(db, Invoice, iid)
    sales.dispatch_invoice(db, user, inv, on=body.date, vehicle_no=body.vehicle_no)
    db.commit()
    return invoice_out(db, inv)


@router.post("/invoices/{iid}/cancel")
def cancel(iid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    inv = get_or_404(db, Invoice, iid)
    sales.cancel_invoice(db, user, inv, body.get("reason") or "Cancelled")
    db.commit()
    return invoice_out(db, inv)


@router.get("/credit-notes")
def credit_notes(db: Session = Depends(get_db), _: User = Depends(require(*READ_ACCOUNTS))):
    return [{**obj(c, "id", "number", "date", "reason", "taxable", "cgst", "sgst", "igst", "total", "goods_returned"),
             "invoice": c.invoice.number, "customer": c.invoice.customer_name}
            for c in db.scalars(select(CreditNote).order_by(CreditNote.id.desc()))]


# --------------------------------------------------------------------------- payments & receivables
class PaymentIn(BaseModel):
    customer_id: int
    amount: Decimal
    mode: str = "UPI"
    reference: str | None = None
    invoice_id: int | None = None
    date: Date | None = None


def payment_out(p: Payment) -> dict:
    return {**obj(p, "id", "number", "date", "amount", "mode", "reference"), "customer": p.customer.name,
            "customer_id": p.customer_id,
            "allocations": [{"invoice": a.invoice.number, "invoice_id": a.invoice_id, "amount": a.amount}
                            for a in p.allocations]}


@router.get("/payments")
def payments(db: Session = Depends(get_db), _: User = Depends(require(*READ_ACCOUNTS))):
    return [payment_out(p) for p in db.scalars(select(Payment).order_by(Payment.date.desc(), Payment.id.desc()))]


@router.post("/payments")
def create_payment(body: PaymentIn, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    p = receivables.record_payment(db, user, customer_id=body.customer_id, amount=body.amount,
                                   on=body.date or date.today(), mode=body.mode, reference=body.reference,
                                   invoice_id=body.invoice_id)
    db.commit()
    return {**payment_out(p), "customer_outstanding": receivables.customer_outstanding(db, p.customer_id)["outstanding"]}


@router.get("/receivables")
def receivables_list(as_of: str | None = None, db: Session = Depends(get_db),
                     _: User = Depends(require(*READ_ACCOUNTS))):
    return receivables.ageing(db, parse_date(as_of))


@router.get("/receivables/{cid}")
def statement(cid: int, db: Session = Depends(get_db), _: User = Depends(require(*READ_ACCOUNTS))):
    c = get_or_404(db, Customer, cid)
    invs = [invoice_out(db, i) for i in db.scalars(select(Invoice).where(Invoice.customer_id == cid).order_by(Invoice.date))]
    pays = [payment_out(p) for p in db.scalars(select(Payment).where(Payment.customer_id == cid).order_by(Payment.date))]
    return {"customer": obj(c, "id", "code", "name", "gstin", "state_name", "credit_days", "credit_limit"),
            **receivables.customer_outstanding(db, cid), "invoices": invs, "payments": pays}
