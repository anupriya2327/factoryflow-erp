"""BOM-driven production runs with planned-vs-actual variance.

Saving a run, in one transaction:
1. Planned consumption = BOM qty per batch x number of batches (converted to stock unit).
2. Actual consumption = quantity used + quantity damaged, entered by the supervisor.
3. Every material is issued from the stock ledger at its weighted-average rate.
4. Good output is received into finished goods as a new batch (with expiry),
   valued at the run's material cost.
5. Variances beyond the tolerance (default 3%) are flagged:
   material variance % = (actual - planned) / planned x 100
   yield variance %    = (actual output - expected output) / expected output x 100
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Batch, Bom, BomLine, Item, OverheadEntry, ProductionRun, RunConsumption, User
from . import inventory
from .common import ZERO, BusinessError, D, audit, money, pct, qty as q3, tolerance
from .units import to_stock_unit


def active_bom(db: Session, product_id: int) -> Bom:
    bom = db.scalars(select(Bom).where(Bom.product_id == product_id, Bom.is_active.is_(True))
                     .order_by(Bom.version.desc())).first()
    if not bom:
        raise BusinessError("No active BOM for this product", 404)
    return bom


def save_bom(db: Session, user: User, product_id: int, output_qty, lines: list[dict],
             notes: str | None = None) -> Bom:
    """Create a new BOM version; the previous version stays for history."""
    product = db.get(Item, product_id)
    if not product or product.item_type != "FINISHED":
        raise BusinessError("BOM must belong to a finished product")
    if D(output_qty) <= 0 or not lines:
        raise BusinessError("BOM needs a positive output and at least one line")
    prev = db.scalars(select(Bom).where(Bom.product_id == product_id).order_by(Bom.version.desc())).first()
    for b in db.scalars(select(Bom).where(Bom.product_id == product_id)):
        b.is_active = False
    bom = Bom(product_id=product_id, version=(prev.version + 1) if prev else 1,
              output_qty=D(output_qty), notes=notes, is_active=True)
    for ln in lines:
        item = db.get(Item, ln["item_id"])
        if not item or item.item_type == "FINISHED":
            raise BusinessError("BOM lines must be raw or packaging materials")
        to_stock_unit(ln["qty"], ln.get("uom") or item.uom, item)  # validates the unit
        bom.lines.append(BomLine(item_id=item.id, qty=D(ln["qty"]), uom=ln.get("uom") or item.uom))
    db.add(bom)
    db.flush()
    audit(db, user, "CREATE", "bom", bom.id, f"BOM v{bom.version} for {product.name}",
          f"{product.code} v{bom.version}", after={"output_qty": output_qty, "lines": lines})
    return bom


def plan(db: Session, product_id: int, batches) -> dict:
    """Planned materials and output for N batches (used by the run form preview)."""
    bom = active_bom(db, product_id)
    batches = D(batches)
    rows = []
    for ln in bom.lines:
        planned = to_stock_unit(D(ln.qty) * batches, ln.uom, ln.item)
        on_hand = inventory.balance(db, ln.item_id)
        rows.append({"item_id": ln.item_id, "item": ln.item.name, "item_type": ln.item.item_type,
                     "uom": ln.item.uom, "planned_qty": q3(planned), "on_hand": on_hand,
                     "rate": inventory.average_rate(db, ln.item_id),
                     "sufficient": on_hand >= planned})
    return {"bom_id": bom.id, "bom_version": bom.version, "expected_output": q3(D(bom.output_qty) * batches),
            "lines": rows}


def _batch_no(db: Session, product: Item, on: date) -> str:
    stem = f"{product.code}-{on:%Y%m%d}"
    n = len(db.scalars(select(ProductionRun.id).where(ProductionRun.batch_no.like(stem + "-%"))).all())
    return f"{stem}-{n + 1:02d}"


def _issue_lines(db: Session, user: User, run: ProductionRun, entries: list[dict] | None, on: date) -> None:
    """Issue entered materials against the run (adds to anything issued earlier)."""
    by_item = {c.item_id: c for c in run.consumptions}
    for e in entries or []:
        item = db.get(Item, int(e["item_id"]))
        if not item or item.item_type == "FINISHED":
            raise BusinessError("Only raw and packaging materials can be issued")
        uom = e.get("uom") or item.uom
        used = to_stock_unit(D(e.get("used_qty", e.get("qty", 0)) or 0), uom, item)
        damaged = to_stock_unit(D(e.get("damaged_qty", 0) or 0), uom, item)
        if used < 0 or damaged < 0:
            raise BusinessError("Quantities cannot be negative")
        total = q3(used + damaged)
        if total == 0:
            continue
        mv = inventory.issue(db, item, total, movement_type="PRODUCTION_ISSUE", source_type="PRODUCTION",
                             source_id=run.id, source_ref=run.batch_no, on=on, user=user,
                             remarks=f"incl. {damaged.normalize():f} damaged" if damaged else None)
        c = by_item.get(item.id)
        if c is None:
            c = RunConsumption(item_id=item.id, planned_qty=ZERO, actual_qty=ZERO, damaged_qty=ZERO, rate=ZERO,
                               value=ZERO, variance_qty=ZERO, variance_pct=ZERO, flag="OK")
            c.item = item
            run.consumptions.append(c)
            by_item[item.id] = c
        c.actual_qty = D(c.actual_qty) + total
        c.damaged_qty = D(c.damaged_qty) + damaged
        c.value = D(c.value) - D(mv.value)
        c.rate = (D(c.value) / D(c.actual_qty)).quantize(D("0.0001"))
    db.flush()


def start_run(db: Session, user: User, *, product_id: int, on: date, batches=1,
              issues: list[dict] | None = None, notes: str | None = None) -> ProductionRun:
    """Step 1 of a run: issue raw materials to the floor. Their value sits in work in progress."""
    product = db.get(Item, product_id)
    if not product or product.item_type != "FINISHED":
        raise BusinessError("Choose a finished product")
    batches = D(batches)
    if batches <= 0:
        raise BusinessError("Batches must be positive")
    bom = active_bom(db, product_id)
    run = ProductionRun(batch_no=_batch_no(db, product, on), product_id=product.id, bom_id=bom.id,
                        bom_version=bom.version, date=on, batches=batches,
                        expected_output=q3(D(bom.output_qty) * batches), actual_output=ZERO,
                        status="IN_PROGRESS", operator_id=user.id, notes=notes)
    db.add(run)
    db.flush()
    for ln in bom.lines:
        c = RunConsumption(item_id=ln.item_id, planned_qty=q3(to_stock_unit(D(ln.qty) * batches, ln.uom, ln.item)),
                           actual_qty=ZERO, damaged_qty=ZERO, rate=ZERO, value=ZERO, variance_qty=ZERO,
                           variance_pct=ZERO, flag="OK")
        c.item = ln.item
        run.consumptions.append(c)
    db.flush()
    _issue_lines(db, user, run, issues, on)
    audit(db, user, "START", "production_run", run.id,
          f"Run {run.batch_no} started: {batches.normalize():f} batch(es) of {product.name}, "
          f"materials issued ₹{sum((D(c.value) for c in run.consumptions), ZERO)}", run.batch_no,
          after={"issues": issues})
    return run


def complete_run(db: Session, user: User, run: ProductionRun, *, actual_output, issues: list[dict] | None = None,
                 scrap_qty=0, on: date | None = None, issue_unentered_per_bom: bool = True) -> ProductionRun:
    """Step 2: record packing (packaging issued, damaged) and good output; compute variances."""
    if run.status != "IN_PROGRESS":
        raise BusinessError(f"Run is {run.status}, not in progress")
    actual_output = D(actual_output)
    if actual_output < 0:
        raise BusinessError("Output cannot be negative")
    on = on or run.date
    _issue_lines(db, user, run, issues, on)
    if issue_unentered_per_bom:  # a BOM line nobody entered is assumed issued exactly per standard
        missing = [{"item_id": c.item_id, "used_qty": c.planned_qty} for c in run.consumptions
                   if D(c.actual_qty) == 0 and D(c.planned_qty) > 0]
        _issue_lines(db, user, run, missing, on)
    tol = tolerance(db)
    material = ZERO
    for c in run.consumptions:
        planned, actual = D(c.planned_qty), D(c.actual_qty)
        c.variance_qty = actual - planned
        c.variance_pct = pct(c.variance_qty, planned) if planned else (D(100) if actual else ZERO)
        c.flag = "EXCESS" if D(c.variance_pct) > tol else "UNDER" if D(c.variance_pct) < -tol else "OK"
        material += D(c.value)
    run.material_cost = money(material)
    run.actual_output, run.scrap_qty = actual_output, D(scrap_qty)
    run.yield_variance_pct = pct(actual_output - D(run.expected_output), run.expected_output)
    run.yield_flagged = abs(D(run.yield_variance_pct)) > tol
    run.status = "COMPLETED"
    product = run.product or db.get(Item, run.product_id)
    if actual_output > 0:
        batch = Batch(batch_no=run.batch_no, item_id=product.id, run_id=run.id, mfg_date=on,
                      expiry_date=on + timedelta(days=product.shelf_life_days or 90), qty_produced=actual_output)
        db.add(batch)
        db.flush()
        inventory.receive(db, product, actual_output, run.material_cost / actual_output, value=run.material_cost,
                          movement_type="PRODUCTION_OUTPUT", source_type="PRODUCTION", source_id=run.id,
                          source_ref=run.batch_no, on=on, user=user, batch_id=batch.id)
    db.flush()
    audit(db, user, "COMPLETE", "production_run", run.id,
          f"Run {run.batch_no} completed: {actual_output.normalize():f} of {D(run.expected_output).normalize():f} "
          f"{product.name} (yield {run.yield_variance_pct}%), material ₹{run.material_cost}", run.batch_no,
          after={"actual_output": actual_output, "issues": issues, "scrap": scrap_qty})
    return run


def create_run(db: Session, user: User, *, product_id: int, on: date, batches=1, actual_output,
               consumptions: list[dict] | None = None, scrap_qty=0, notes: str | None = None) -> ProductionRun:
    """One-shot run: issue everything and record output together."""
    run = start_run(db, user, product_id=product_id, on=on, batches=batches, issues=consumptions, notes=notes)
    return complete_run(db, user, run, actual_output=actual_output, scrap_qty=scrap_qty, on=on)


def reverse_run(db: Session, user: User, run: ProductionRun, reason: str) -> ProductionRun:
    """Posted runs are not deleted: reverse every movement they made."""
    if run.status == "REVERSED":
        raise BusinessError("Run is already reversed")
    from ..models import StockMovement
    for mv in db.scalars(select(StockMovement).where(StockMovement.source_type == "PRODUCTION",
                                                     StockMovement.source_id == run.id)).all():
        inventory.post(db, item=mv.item, qty=-D(mv.qty), rate=mv.rate, value=-D(mv.value),
                       movement_type="REVERSAL", source_type="PRODUCTION", source_id=run.id,
                       source_ref=run.batch_no, on=date.today(), user=user, batch_id=mv.batch_id,
                       remarks=f"Reversal: {reason}")
    run.status = "REVERSED"
    audit(db, user, "REVERSE", "production_run", run.id, f"Run {run.batch_no} reversed: {reason}", run.batch_no)
    return run


def add_overhead(db: Session, user: User, *, category: str, amount, on: date, run_id: int | None = None,
                 notes: str | None = None) -> OverheadEntry:
    if D(amount) <= 0:
        raise BusinessError("Amount must be positive")
    if category not in ("LABOUR", "GAS_POWER", "OTHER"):
        raise BusinessError("Category must be LABOUR, GAS_POWER or OTHER")
    run = db.get(ProductionRun, run_id) if run_id else None
    if run_id and not run:
        raise BusinessError("Production run not found", 404)
    oh = OverheadEntry(date=on, period=f"{(run.date if run else on):%Y-%m}", run_id=run_id, category=category,
                       amount=money(amount), notes=notes, created_by=user.id)
    db.add(oh)
    db.flush()
    audit(db, user, "CREATE", "overhead", oh.id,
          f"{category} ₹{oh.amount} " + (f"for run {run.batch_no}" if run else f"for {oh.period}"),
          run.batch_no if run else oh.period)
    return oh
