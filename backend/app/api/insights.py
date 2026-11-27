"""Reports + exports, dashboard, alerts, audit trail and the guided demo / benchmark."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import benchmark
from ..database import get_db
from ..models import AuditLog, User
from ..security import READ_ACCOUNTS, READ_STOCK, current_user, require
from ..services import alerts, analytics, exports, reports
from ..services.common import get_setting
from .common import parse_date

router = APIRouter(prefix="/api", tags=["reports, dashboard & demo"])

REPORT_ROLES = {
    "stock-summary": READ_STOCK, "stock-ledger": READ_STOCK, "batches": READ_STOCK, "production": READ_STOCK,
    "costing": READ_STOCK + ("owner",), "purchase-register": READ_STOCK,
}
CATALOGUE = [
    ("sales-register", "Sales register", "Sales"), ("sales-by-customer", "Customer-wise sales", "Sales"),
    ("sales-by-product", "Product-wise sales", "Sales"), ("gst-summary", "GST summary (GSTR-1 / 3B)", "Tax"),
    ("purchase-register", "Purchase register", "Purchases"), ("stock-summary", "Stock summary", "Inventory"),
    ("stock-ledger", "Stock ledger", "Inventory"), ("batches", "Batch & expiry register", "Inventory"),
    ("production", "Production: planned vs actual", "Production"), ("costing", "Cost per packet", "Production"),
    ("collections", "Payments & collections", "Receivables"), ("outstanding", "Outstanding & ageing", "Receivables"),
    ("audit", "Audit trail", "Audit"),
]


@router.get("/reports")
def catalogue(user: User = Depends(current_user)):
    return [{"key": k, "title": t, "group": g} for k, t, g in CATALOGUE
            if user.role in REPORT_ROLES.get(k, READ_ACCOUNTS)]


@router.get("/reports/{key}")
def report(key: str, date_from: str | None = None, date_to: str | None = None, item_id: int | None = None,
           format: str = "json", db: Session = Depends(get_db), user: User = Depends(current_user)):
    if key not in reports.REPORTS:
        raise HTTPException(404, "Unknown report")
    if user.role not in REPORT_ROLES.get(key, READ_ACCOUNTS):
        raise HTTPException(403, f"Role '{user.role}' cannot open this report")
    rep = reports.run_report(db, key, parse_date(date_from), parse_date(date_to), item_id=item_id)
    if 8 in benchmark.done_steps(db) and get_setting(db, "benchmark_reports_viewed", "") != "yes":
        from ..services.common import set_setting
        set_setting(db, "benchmark_reports_viewed", "yes")  # step 9 of the guided demo
        db.commit()
    name = f"FactoryFlow-{key}-{date_from or 'all'}-to-{date_to or 'today'}"
    if format == "csv":
        return Response(exports.to_csv(rep), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
    if format == "xlsx":
        return Response(exports.to_xlsx(rep),
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})
    if format == "pdf":
        return Response(exports.to_pdf(rep), media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{name}.pdf"'})
    return rep


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(require("owner", "admin", "auditor"))):
    return analytics.dashboard(db)


@router.get("/alerts")
def alert_centre(db: Session = Depends(get_db), user: User = Depends(require("owner", "admin", "production", "auditor"))):
    al = alerts.compute(db)
    if user.role == "production":
        al = [a for a in al if a["category"] in ("Inventory", "Production")]
    return al


@router.get("/salesman/summary")
def my_summary(db: Session = Depends(get_db), user: User = Depends(require("salesman"))):
    return analytics.salesman_summary(db, user.id)


@router.get("/audit")
def audit_log(entity_type: str | None = None, entity_ref: str | None = None, limit: int = 200,
              db: Session = Depends(get_db), _: User = Depends(require(*READ_ACCOUNTS))):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_ref:
        stmt = stmt.where(AuditLog.entity_ref == entity_ref)
    return [{"id": a.id, "ts": a.ts, "user": a.username, "action": a.action, "entity_type": a.entity_type,
             "entity_id": a.entity_id, "entity_ref": a.entity_ref, "summary": a.summary, "before": a.before,
             "after": a.after} for a in db.scalars(stmt)]


# --------------------------------------------------------------------------- demo / benchmark
def demo_enabled(db) -> bool:
    return os.environ.get("FACTORYFLOW_DEMO", "1") == "1" and get_setting(db, "demo_mode", "false") == "true"


@router.get("/demo/status")
def demo_status(db: Session = Depends(get_db), _: User = Depends(current_user)):
    done = benchmark.done_steps(db)
    return {"demo_mode": demo_enabled(db),
            "steps": [{"n": n, "title": t, "done": n in done} for n, t in benchmark.STEPS.items()]}


@router.get("/demo/benchmark/checks")
def benchmark_checks(db: Session = Depends(get_db), _: User = Depends(current_user)):
    rows = benchmark.checks(db)
    return {"passed": sum(r["pass"] for r in rows), "total": len(rows), "checks": rows}


@router.post("/demo/benchmark/step/{n}")
def benchmark_step(n: int, db: Session = Depends(get_db), _: User = Depends(require("owner", "admin"))):
    if not demo_enabled(db):
        raise HTTPException(403, "Guided steps are only available in demo mode")
    if n not in benchmark.STEPS:
        raise HTTPException(404, "Steps are 1 to 9")
    try:
        res = benchmark.run_step(db, n)
    except ValueError as e:
        raise HTTPException(409, str(e))
    db.commit()
    return res


class ResetIn(BaseModel):
    confirm: str
    with_history: bool = True
    run_benchmark: bool = False


@router.post("/demo/reset")
def demo_reset(body: ResetIn, db: Session = Depends(get_db), user: User = Depends(require("owner", "admin"))):
    """Rebuild the demo database. Refused unless the server runs in demo mode and the user types RESET."""
    if not demo_enabled(db):
        raise HTTPException(403, "Reset is disabled outside demo mode")
    if body.confirm != "RESET":
        raise HTTPException(422, "Type RESET to confirm")
    db.close()
    from ..cli import rebuild
    rebuild(with_history=body.with_history, run_benchmark=body.run_benchmark)
    return {"status": "reset", "with_history": body.with_history, "benchmark_run": body.run_benchmark}
