"""Shared helpers: exact rounding, document numbering, settings and audit trail."""
from __future__ import annotations

import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuditLog, Sequence, Setting, User

ZERO = Decimal("0")
PAISA = Decimal("0.01")


class BusinessError(Exception):
    """A rule violation the user can fix (maps to HTTP 400, or 409 for conflicts)."""

    def __init__(self, message: str, status: int = 400, detail: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.detail = detail or {}


def D(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return ZERO
    return Decimal(str(value))


def money(value) -> Decimal:
    """Round to paise, half-up (the convention used on Indian tax invoices)."""
    return D(value).quantize(PAISA, rounding=ROUND_HALF_UP)


def qty(value) -> Decimal:
    return D(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def rate(value) -> Decimal:
    return D(value).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def pct(part, whole) -> Decimal:
    whole = D(whole)
    if whole == 0:
        return ZERO
    return (D(part) * 100 / whole).quantize(PAISA, rounding=ROUND_HALF_UP)


def financial_year(d: date) -> str:
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


PREFIX = {
    "SO": "SO", "INV": "FF", "PUR": "PUR", "RUN": "RUN", "DSP": "DSP",
    "CN": "CN", "RCPT": "RCPT", "ADJ": "ADJ",
}


def next_number(db: Session, kind: str, d: date) -> str:
    """Gap-free numbering per document kind and financial year, e.g. FF/2026-27/0001."""
    fy = financial_year(d)
    seq = db.scalar(select(Sequence).where(Sequence.name == kind, Sequence.fy == fy))
    if seq is None:
        seq = Sequence(name=kind, fy=fy, last=0)
        db.add(seq)
    seq.last += 1
    db.flush()
    return f"{PREFIX.get(kind, kind)}/{fy}/{seq.last:04d}"


def get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.get(Setting, key)
    return row.value if row else default


def set_setting(db: Session, key: str, value: str) -> None:
    row = db.get(Setting, key)
    if row:
        row.value = value
    else:
        db.add(Setting(key=key, value=value))


def tolerance(db: Session) -> Decimal:
    return D(get_setting(db, "variance_tolerance_pct", "3"))


def _default(o):
    if isinstance(o, Decimal):
        return str(o)
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return str(o)


def audit(db: Session, user: User | None, action: str, entity_type: str, entity_id: int | None,
          summary: str, entity_ref: str | None = None, before=None, after=None) -> None:
    db.add(AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        action=action, entity_type=entity_type, entity_id=entity_id, entity_ref=entity_ref,
        summary=summary[:300],
        before=json.dumps(before, default=_default) if before is not None else None,
        after=json.dumps(after, default=_default) if after is not None else None,
    ))
