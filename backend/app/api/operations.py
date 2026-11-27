"""Inventory, purchases, production runs, overheads, batches and traceability."""
from __future__ import annotations

import math
from datetime import date
from datetime import date as Date
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (Batch, Dispatch, DispatchLine, Item, OverheadEntry, ProductionRun, Purchase, SalesOrder, StockAdjustment,
                      StockMovement, User)
from ..security import PRODUCTION, READ_STOCK, require
from ..services import costing, inventory, production, purchasing, reports
from ..services.common import BusinessError, D, audit, next_number
from .common import get_or_404, obj, parse_date

router = APIRouter(prefix="/api", tags=["inventory & production"])


def mv_out(m: StockMovement) -> dict:
    return {"id": m.id, "date": m.date, "item": m.item.name, "item_code": m.item.code, "uom": m.item.uom,
            "qty": m.qty, "rate": m.rate, "value": m.value, "movement_type": m.movement_type,
            "source_type": m.source_type, "source_id": m.source_id, "source_ref": m.source_ref,
            "batch": m.batch.batch_no if m.batch else None, "remarks": m.remarks}


# --------------------------------------------------------------------------- stock
@router.get("/stock")
def stock(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    rows = []
    for it in db.scalars(select(Item).order_by(Item.item_type, Item.name)):
        bal = inventory.balance(db, it.id)
        rows.append({"item_id": it.id, "code": it.code, "name": it.name, "item_type": it.item_type, "uom": it.uom,
                     "balance": bal, "reserved": inventory.reserved_qty(db, it.id) if it.item_type == "FINISHED" else 0,
                     "value": inventory.stock_value(db, it.id), "avg_rate": inventory.average_rate(db, it.id),
                     "reorder_level": it.reorder_level, "low": D(it.reorder_level) > 0 and bal < D(it.reorder_level)})
    wip = [{"batch_no": r.batch_no, "product": r.product.name, "value": sum((D(c.value) for c in r.consumptions), D(0))}
           for r in db.scalars(select(ProductionRun).where(ProductionRun.status == "IN_PROGRESS"))]
    return {"items": rows, "work_in_progress": wip}


@router.get("/stock/movements")
def movements(item_id: int | None = None, source_type: str | None = None, limit: int = 200,
              db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    stmt = select(StockMovement).order_by(StockMovement.id.desc()).limit(limit)
    if item_id:
        stmt = stmt.where(StockMovement.item_id == item_id)
    if source_type:
        stmt = stmt.where(StockMovement.source_type == source_type)
    return [mv_out(m) for m in db.scalars(stmt)]


@router.get("/stock/ledger")
def ledger(item_id: int | None = None, date_from: str | None = None, date_to: str | None = None,
           db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    return reports.run_report(db, "stock-ledger", parse_date(date_from), parse_date(date_to), item_id=item_id)


class AdjustmentIn(BaseModel):
    item_id: int
    qty: Decimal  # signed, stock unit
    reason: str
    date: Date | None = None


@router.post("/stock/adjustments")
def adjust(body: AdjustmentIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    it = get_or_404(db, Item, body.item_id)
    on = body.date or date.today()
    if body.qty == 0 or not body.reason.strip():
        raise BusinessError("Give a non-zero quantity and a reason")
    adj = StockAdjustment(number=next_number(db, "ADJ", on), date=on, item_id=it.id, qty=body.qty, reason=body.reason,
                          created_by=user.id)
    db.add(adj)
    db.flush()
    inventory.post(db, item=it, qty=body.qty, rate=inventory.average_rate(db, it.id), movement_type="ADJUSTMENT",
                   source_type="ADJUSTMENT", source_id=adj.id, source_ref=adj.number, on=on, user=user,
                   remarks=body.reason)
    audit(db, user, "CREATE", "stock_adjustment", adj.id, f"Adjustment {adj.number}: {body.qty} {it.uom} {it.name} "
          f"({body.reason})", adj.number)
    db.commit()
    return {"number": adj.number}


# --------------------------------------------------------------------------- purchases
class PurchaseLineIn(BaseModel):
    item_id: int
    qty: Decimal
    uom: str | None = None
    rate: Decimal
    gst_rate: Decimal = Decimal(0)


class PurchaseIn(BaseModel):
    supplier_id: int
    date: Date | None = None
    supplier_invoice: str | None = None
    lines: list[PurchaseLineIn]


def purchase_out(p: Purchase) -> dict:
    return {**obj(p, "id", "number", "date", "supplier_invoice", "taxable", "tax", "total"), "supplier": p.supplier.name,
            "lines": [{**obj(l, "item_id", "qty", "uom", "rate", "amount", "gst_rate", "tax"), "item": l.item.name}
                      for l in p.lines]}


@router.get("/purchases")
def purchases(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    return [purchase_out(p) for p in db.scalars(select(Purchase).order_by(Purchase.date.desc(), Purchase.id.desc()))]


@router.post("/purchases")
def create_purchase(body: PurchaseIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    p = purchasing.create_purchase(db, user, supplier_id=body.supplier_id, on=body.date or date.today(),
                                   supplier_invoice=body.supplier_invoice, lines=[l.model_dump() for l in body.lines])
    db.commit()
    return purchase_out(p)


# --------------------------------------------------------------------------- production
def run_out(db, r: ProductionRun, detail: bool = False) -> dict:
    out = {**obj(r, "id", "batch_no", "product_id", "bom_id", "bom_version", "date", "batches", "expected_output",
                 "actual_output", "scrap_qty", "yield_variance_pct", "yield_flagged", "material_cost", "status", "notes"),
           "product": r.product.name, "operator": r.operator.full_name if r.operator else None,
           "flags": sum(1 for c in r.consumptions if c.flag != "OK") + (1 if r.yield_flagged else 0),
           "consumptions": [{**obj(c, "item_id", "planned_qty", "actual_qty", "damaged_qty", "rate", "value",
                                   "variance_qty", "variance_pct", "flag"),
                             "item": c.item.name, "item_type": c.item.item_type, "uom": c.item.uom,
                             "variance_value": (D(c.variance_qty) * D(c.rate)).quantize(Decimal("0.01"))}
                            for c in r.consumptions]}
    if r.status == "COMPLETED":
        out["cost"] = costing.run_cost(db, r)
    if detail:
        out["movements"] = [mv_out(m) for m in db.scalars(select(StockMovement).where(
            StockMovement.source_type == "PRODUCTION", StockMovement.source_id == r.id).order_by(StockMovement.id))]
        out["overheads"] = [obj(o, "id", "date", "category", "amount", "notes")
                            for o in db.scalars(select(OverheadEntry).where(OverheadEntry.run_id == r.id))]
        b = db.scalar(select(Batch).where(Batch.run_id == r.id))
        out["batch_id"] = b.id if b else None
    return out


@router.get("/production/plan")
def plan(product_id: int, batches: Decimal = Decimal(1), db: Session = Depends(get_db),
         _: User = Depends(require(*READ_STOCK))):
    return production.plan(db, product_id, batches)


@router.get("/production/planning")
def planning(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    """Production planning from pending orders: how many batches to make to fulfil them."""
    need: dict[int, Decimal] = {}
    for o in db.scalars(select(SalesOrder).where(SalesOrder.status.in_(["SUBMITTED", "APPROVED", "INVOICED"]))):
        for l in o.lines:
            need[l.item_id] = need.get(l.item_id, D(0)) + D(l.qty)
    rows = []
    for item_id, q in need.items():
        it = db.get(Item, item_id)
        on_hand = inventory.balance(db, item_id)
        short = max(D(0), q - on_hand)
        try:
            per = D(production.active_bom(db, item_id).output_qty)
        except BusinessError:
            per = None
        rows.append({"item_id": item_id, "product": it.name, "pending_order_qty": q, "on_hand": on_hand,
                     "shortage": short, "batch_output": per,
                     "batches_to_make": math.ceil(short / per) if per and short > 0 else 0})
    return rows


@router.get("/production/runs")
def runs(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    return [run_out(db, r) for r in db.scalars(select(ProductionRun).order_by(ProductionRun.date.desc(), ProductionRun.id.desc()))]


@router.get("/production/runs/{run_id}")
def run_detail(run_id: int, db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    return run_out(db, get_or_404(db, ProductionRun, run_id), detail=True)


class IssueIn(BaseModel):
    item_id: int
    used_qty: Decimal = Decimal(0)
    damaged_qty: Decimal = Decimal(0)
    uom: str | None = None


class StartRunIn(BaseModel):
    product_id: int
    batches: Decimal = Decimal(1)
    date: Date | None = None
    issues: list[IssueIn] = []
    notes: str | None = None


class CompleteRunIn(BaseModel):
    actual_output: Decimal
    scrap_qty: Decimal = Decimal(0)
    issues: list[IssueIn] = []


@router.post("/production/runs/start")
def start_run(body: StartRunIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    r = production.start_run(db, user, product_id=body.product_id, on=body.date or date.today(), batches=body.batches,
                             issues=[i.model_dump() for i in body.issues], notes=body.notes)
    db.commit()
    return run_out(db, r, True)


@router.post("/production/runs/{run_id}/complete")
def complete_run(run_id: int, body: CompleteRunIn, db: Session = Depends(get_db),
                 user: User = Depends(require(*PRODUCTION))):
    r = production.complete_run(db, user, get_or_404(db, ProductionRun, run_id), actual_output=body.actual_output,
                                scrap_qty=body.scrap_qty, issues=[i.model_dump() for i in body.issues])
    db.commit()
    return run_out(db, r, True)


@router.post("/production/runs/{run_id}/reverse")
def reverse_run(run_id: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("owner", "admin"))):
    r = production.reverse_run(db, user, get_or_404(db, ProductionRun, run_id), body.get("reason") or "No reason given")
    db.commit()
    return run_out(db, r, True)


class OverheadIn(BaseModel):
    category: str
    amount: Decimal
    run_id: int | None = None
    date: Date | None = None
    notes: str | None = None


@router.get("/production/overheads")
def overheads(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    out = []
    for o in db.scalars(select(OverheadEntry).order_by(OverheadEntry.date.desc())):
        run = db.get(ProductionRun, o.run_id) if o.run_id else None
        out.append({**obj(o, "id", "date", "period", "category", "amount", "notes", "run_id"),
                    "batch_no": run.batch_no if run else None})
    return out


@router.post("/production/overheads")
def add_overhead(body: OverheadIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    o = production.add_overhead(db, user, category=body.category, amount=body.amount, on=body.date or date.today(),
                                run_id=body.run_id, notes=body.notes)
    db.commit()
    run = db.get(ProductionRun, o.run_id) if o.run_id else None
    return {"id": o.id, "cost": costing.run_cost(db, run) if run and run.status == "COMPLETED" else None}


# --------------------------------------------------------------------------- batches / traceability
@router.get("/batches")
def batches(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    out = []
    for b in db.scalars(select(Batch).order_by(Batch.mfg_date.desc(), Batch.id.desc())):
        out.append({**obj(b, "id", "batch_no", "item_id", "run_id", "mfg_date", "expiry_date", "qty_produced"),
                    "product": b.item.name, "balance": inventory.balance(db, b.item_id, batch_id=b.id),
                    "days_to_expiry": (b.expiry_date - date.today()).days})
    return out


@router.get("/batches/{batch_id}")
def batch_trace(batch_id: int, db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    """Full traceability: batch -> production run (materials, cost, operator) -> dispatches -> customers."""
    b = get_or_404(db, Batch, batch_id)
    run = db.get(ProductionRun, b.run_id) if b.run_id else None
    dispatches = []
    for dl in db.scalars(select(DispatchLine).where(DispatchLine.batch_id == b.id)):
        d = db.get(Dispatch, dl.dispatch_id)
        dispatches.append({"dispatch": d.number, "date": d.date, "invoice": d.invoice.number,
                           "invoice_id": d.invoice_id, "customer": d.invoice.customer_name, "qty": dl.qty})
    return {**obj(b, "id", "batch_no", "mfg_date", "expiry_date", "qty_produced"), "product": b.item.name,
            "balance": inventory.balance(db, b.item_id, batch_id=b.id),
            "run": run_out(db, run, detail=True) if run else None,
            "movements": [mv_out(m) for m in db.scalars(select(StockMovement).where(StockMovement.batch_id == b.id)
                                                         .order_by(StockMovement.id))],
            "dispatches": dispatches}
