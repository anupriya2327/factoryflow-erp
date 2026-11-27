"""Shared API helpers: model-to-dict, date parsing and exact-decimal JSON."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import fastapi.encoders as enc
from fastapi import HTTPException

# Return Decimals as exact strings ("187.50"), never binary floats.
enc.ENCODERS_BY_TYPE[Decimal] = lambda d: format(d, "f")


def obj(o, *fields: str, **extra) -> dict:
    out = {f: getattr(o, f) for f in fields}
    out.update(extra)
    return out


def get_or_404(db, model, id_):
    row = db.get(model, id_)
    if row is None:
        raise HTTPException(404, f"{model.__name__} {id_} not found")
    return row


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise HTTPException(422, f"Bad date '{s}', use YYYY-MM-DD")
