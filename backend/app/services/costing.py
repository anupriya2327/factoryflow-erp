"""Cost per packet.

Material cost   : issues valued at moving weighted-average purchase rate (see inventory.py).
Direct overhead : labour / gas / power entered against a specific run go 100% to that run.
Monthly overhead: overheads entered for a month without a run are allocated to that month's
                  runs in proportion to good packets produced.
Cost per packet = (material + direct overhead + allocated monthly overhead) / good output.
Margin per packet = selling price (before GST) - cost per packet.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import OverheadEntry, ProductionRun
from .common import ZERO, D, money, pct, rate as r4


def _period_allocation(db: Session, period: str) -> dict[int, Decimal]:
    pool = sum((D(o.amount) for o in db.scalars(select(OverheadEntry).where(
        OverheadEntry.period == period, OverheadEntry.run_id.is_(None)))), ZERO)
    runs = [r for r in db.scalars(select(ProductionRun).where(ProductionRun.status == "COMPLETED"))
            if f"{r.date:%Y-%m}" == period]
    total_out = sum((D(r.actual_output) for r in runs), ZERO)
    if pool == 0 or total_out == 0:
        return {}
    return {r.id: pool * D(r.actual_output) / total_out for r in runs}


def run_cost(db: Session, run: ProductionRun) -> dict:
    direct = defaultdict(lambda: ZERO)
    for o in db.scalars(select(OverheadEntry).where(OverheadEntry.run_id == run.id)):
        direct[o.category] += D(o.amount)
    allocated = _period_allocation(db, f"{run.date:%Y-%m}").get(run.id, ZERO)
    material = D(run.material_cost)
    overhead = sum(direct.values(), ZERO) + allocated
    total = material + overhead
    out = D(run.actual_output)
    cpp = total / out if out else ZERO
    price = D(run.product.selling_price or 0)
    margin = price - cpp
    return {
        "run_id": run.id, "batch_no": run.batch_no, "product": run.product.name, "date": run.date,
        "good_output": out, "material_cost": money(material),
        "labour": money(direct["LABOUR"]), "gas_power": money(direct["GAS_POWER"]), "other": money(direct["OTHER"]),
        "allocated_monthly_overhead": money(allocated), "overhead_cost": money(overhead),
        "total_cost": money(total), "material_cost_per_packet": r4(material / out) if out else ZERO,
        "cost_per_packet": r4(cpp), "cost_per_packet_rounded": money(cpp), "selling_price": price,
        "margin_per_packet": money(margin), "margin_pct": pct(margin, price) if price else ZERO,
    }


def product_costs(db: Session, date_from=None, date_to=None) -> list[dict]:
    """Weighted cost per packet per product over the runs in the range."""
    agg: dict[int, dict] = {}
    for run in db.scalars(select(ProductionRun).where(ProductionRun.status == "COMPLETED").order_by(ProductionRun.date)):
        if date_from and run.date < date_from or date_to and run.date > date_to:
            continue
        c = run_cost(db, run)
        a = agg.setdefault(run.product_id, {"product_id": run.product_id, "product": run.product.name,
                                            "runs": 0, "good_output": ZERO, "material_cost": ZERO,
                                            "overhead_cost": ZERO, "total_cost": ZERO,
                                            "selling_price": D(run.product.selling_price or 0)})
        a["runs"] += 1
        for k in ("good_output", "material_cost", "overhead_cost", "total_cost"):
            a[k] += D(c[k])
    out = []
    for a in agg.values():
        cpp = a["total_cost"] / a["good_output"] if a["good_output"] else ZERO
        a["cost_per_packet"] = money(cpp)
        a["margin_per_packet"] = money(a["selling_price"] - cpp)
        a["margin_pct"] = pct(a["selling_price"] - cpp, a["selling_price"]) if a["selling_price"] else ZERO
        out.append(a)
    return out


def latest_cost_per_packet(db: Session, product_id: int) -> Decimal | None:
    run = db.scalars(select(ProductionRun).where(ProductionRun.product_id == product_id,
                                                 ProductionRun.status == "COMPLETED")
                     .order_by(ProductionRun.date.desc(), ProductionRun.id.desc())).first()
    return D(run_cost(db, run)["cost_per_packet"]) if run else None
