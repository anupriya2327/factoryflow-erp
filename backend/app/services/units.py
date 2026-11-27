"""Unit-of-measure conversion.

Every item has one stock-keeping unit (kg, l, pcs or pkt). Quantities entered
in another unit of the same dimension are converted exactly with Decimal
factors. "ctn" (carton of packets) is item-specific: it is only valid for a
finished product and uses that product's ``units_per_carton``.
"""
from __future__ import annotations

from decimal import Decimal

from .common import BusinessError, D

# code: (name, dimension, factor to the dimension's base unit)
UNITS: dict[str, tuple[str, str, Decimal | None]] = {
    "kg": ("Kilogram", "mass", Decimal("1")),
    "g": ("Gram", "mass", Decimal("0.001")),
    "l": ("Litre", "volume", Decimal("1")),
    "ml": ("Millilitre", "volume", Decimal("0.001")),
    "pcs": ("Piece", "count", Decimal("1")),
    "pkt": ("Packet", "count", Decimal("1")),
    "ctn": ("Carton of packets", "pack", None),
}


def to_base(quantity, uom: str, item=None) -> tuple[Decimal, str]:
    """Return (quantity in the dimension's base unit, dimension)."""
    if uom not in UNITS:
        raise BusinessError(f"Unknown unit '{uom}'")
    _, dim, factor = UNITS[uom]
    if uom == "ctn":
        per = getattr(item, "units_per_carton", None)
        if not per or getattr(item, "item_type", None) != "FINISHED":
            raise BusinessError(f"'ctn' is only valid for finished products with a carton size")
        return D(quantity) * Decimal(per), "count"
    return D(quantity) * factor, dim


def convert(quantity, from_uom: str, to_uom: str, item=None) -> Decimal:
    """Convert ``quantity`` from one unit to another, exactly."""
    if from_uom == to_uom:
        return D(quantity)
    base, dim = to_base(quantity, from_uom, item)
    if to_uom == "ctn":
        per = getattr(item, "units_per_carton", None)
        if not per:
            raise BusinessError("Item has no carton size")
        if dim != "count":
            raise BusinessError(f"Cannot convert {from_uom} to cartons")
        return base / Decimal(per)
    _, to_dim, to_factor = UNITS[to_uom]
    if dim != to_dim:
        raise BusinessError(f"Cannot convert {from_uom} ({dim}) to {to_uom} ({to_dim})")
    return base / to_factor


def to_stock_unit(quantity, uom: str, item) -> Decimal:
    return convert(quantity, uom, item.uom, item)
