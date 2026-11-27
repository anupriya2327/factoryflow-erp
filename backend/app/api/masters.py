"""Masters: units, items (raw / packaging / finished), customers, suppliers, BOMs, settings."""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Bom, Customer, Item, Supplier, UnitOfMeasure, User
from ..security import ALL, MANAGE_SALES, PRODUCTION, READ_STOCK, current_user, require
from ..services import inventory, production
from ..services.common import audit, get_setting, set_setting
from ..services.sales import price_for
from .common import get_or_404, obj

router = APIRouter(prefix="/api", tags=["masters"])

ITEM_FIELDS = ("id", "code", "name", "item_type", "uom", "reorder_level", "hsn_code", "gst_rate", "selling_price",
               "pack_size", "units_per_carton", "shelf_life_days", "active")


def item_out(db, it: Item) -> dict:
    return obj(it, *ITEM_FIELDS, balance=inventory.balance(db, it.id), avg_rate=inventory.average_rate(db, it.id),
               value=inventory.stock_value(db, it.id))


@router.get("/units")
def units(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [obj(u, "code", "name", "dimension", "factor") for u in db.scalars(select(UnitOfMeasure))]


@router.get("/items")
def list_items(type: str | None = None, db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    stmt = select(Item).order_by(Item.item_type, Item.name)
    if type:
        stmt = stmt.where(Item.item_type == type.upper())
    return [item_out(db, i) for i in db.scalars(stmt)]


class ItemIn(BaseModel):
    code: str
    name: str
    item_type: str
    uom: str
    reorder_level: Decimal = Decimal(0)
    hsn_code: str | None = None
    gst_rate: Decimal = Decimal(0)
    selling_price: Decimal | None = None
    pack_size: str | None = None
    units_per_carton: int | None = None
    shelf_life_days: int | None = None
    active: bool = True


@router.post("/items")
def create_item(body: ItemIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    if body.item_type not in ("RAW", "PACKAGING", "FINISHED"):
        raise HTTPException(422, "item_type must be RAW, PACKAGING or FINISHED")
    if db.scalar(select(Item).where(Item.code == body.code)):
        raise HTTPException(409, "Item code already exists")
    if not db.get(UnitOfMeasure, body.uom) or body.uom == "ctn":
        raise HTTPException(422, "Stock unit must be one of kg, g, l, ml, pcs, pkt")
    it = Item(**body.model_dump())
    db.add(it)
    db.flush()
    audit(db, user, "CREATE", "item", it.id, f"Item {it.code} created", it.code, after=body.model_dump())
    db.commit()
    return item_out(db, it)


@router.put("/items/{item_id}")
def update_item(item_id: int, body: ItemIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    it = get_or_404(db, Item, item_id)
    before = obj(it, *ITEM_FIELDS)
    data = body.model_dump()
    if data["uom"] != it.uom and inventory.balance(db, it.id) != 0:
        raise HTTPException(409, "Cannot change the stock unit of an item that has stock")
    for k, v in data.items():
        setattr(it, k, v)
    audit(db, user, "EDIT", "item", it.id, f"Item {it.code} edited", it.code, before=before, after=data)
    db.commit()
    return item_out(db, it)


@router.get("/pricelist")
def pricelist(customer_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(current_user)):
    """Finished products with price (customer-specific if any) and available stock, for order entry."""
    out = []
    for it in db.scalars(select(Item).where(Item.item_type == "FINISHED", Item.active.is_(True)).order_by(Item.name)):
        out.append({"id": it.id, "code": it.code, "name": it.name, "pack_size": it.pack_size, "uom": it.uom,
                    "units_per_carton": it.units_per_carton, "gst_rate": it.gst_rate,
                    "price": price_for(db, customer_id, it) if customer_id else it.selling_price,
                    "available": inventory.available_qty(db, it.id)})
    return out


# --------------------------------------------------------------------------- customers & suppliers
CUST_FIELDS = ("id", "code", "name", "customer_type", "gstin", "state_code", "state_name", "address", "phone", "email",
               "credit_days", "credit_limit", "salesman_id", "active")


class CustomerIn(BaseModel):
    code: str
    name: str
    customer_type: str = "RETAILER"
    gstin: str | None = None
    state_code: str
    state_name: str
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    credit_days: int = 30
    credit_limit: Decimal = Decimal(0)
    salesman_id: int | None = None
    active: bool = True


def _check_gstin(body: CustomerIn):
    if body.gstin:
        g = body.gstin.strip().upper()
        if len(g) != 15 or g[:2] != body.state_code:
            raise HTTPException(422, "GSTIN must be 15 characters and start with the customer's state code")
        body.gstin = g


@router.get("/customers")
def customers(db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = select(Customer).where(Customer.active.is_(True)).order_by(Customer.name)
    if user.role == "salesman":
        stmt = stmt.where(Customer.salesman_id == user.id)
    from ..services.receivables import customer_outstanding
    return [obj(c, *CUST_FIELDS, outstanding=customer_outstanding(db, c.id)["outstanding"]) for c in db.scalars(stmt)]


@router.post("/customers")
def create_customer(body: CustomerIn, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    _check_gstin(body)
    if db.scalar(select(Customer).where(Customer.code == body.code)):
        raise HTTPException(409, "Customer code already exists")
    c = Customer(**body.model_dump())
    db.add(c)
    db.flush()
    audit(db, user, "CREATE", "customer", c.id, f"Customer {c.name} created", c.code)
    db.commit()
    return obj(c, *CUST_FIELDS)


@router.put("/customers/{cid}")
def update_customer(cid: int, body: CustomerIn, db: Session = Depends(get_db), user: User = Depends(require(*MANAGE_SALES))):
    _check_gstin(body)
    c = get_or_404(db, Customer, cid)
    before = obj(c, *CUST_FIELDS)
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    audit(db, user, "EDIT", "customer", c.id, f"Customer {c.name} edited", c.code, before=before, after=body.model_dump())
    db.commit()
    return obj(c, *CUST_FIELDS)


@router.get("/salesmen")
def salesmen(db: Session = Depends(get_db), _: User = Depends(require(*MANAGE_SALES, "auditor"))):
    return [obj(u, "id", "username", "full_name") for u in db.scalars(select(User).where(User.role == "salesman"))]


class SupplierIn(BaseModel):
    code: str
    name: str
    gstin: str | None = None
    state_code: str = "33"
    phone: str | None = None


@router.get("/suppliers")
def suppliers(db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    return [obj(s, "id", "code", "name", "gstin", "state_code", "phone") for s in db.scalars(select(Supplier).order_by(Supplier.name))]


@router.post("/suppliers")
def create_supplier(body: SupplierIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    s = Supplier(**body.model_dump())
    db.add(s)
    db.flush()
    audit(db, user, "CREATE", "supplier", s.id, f"Supplier {s.name} created", s.code)
    db.commit()
    return obj(s, "id", "code", "name", "gstin", "state_code", "phone")


# --------------------------------------------------------------------------- BOM
def bom_out(db, b: Bom) -> dict:
    lines = []
    total = Decimal(0)
    for ln in b.lines:
        from ..services.units import to_stock_unit
        stock_qty = to_stock_unit(ln.qty, ln.uom, ln.item)
        rate = inventory.average_rate(db, ln.item_id)
        cost = (stock_qty * rate).quantize(Decimal("0.01"))
        total += cost
        lines.append({"id": ln.id, "item_id": ln.item_id, "item": ln.item.name, "item_type": ln.item.item_type,
                      "qty": ln.qty, "uom": ln.uom, "stock_qty": stock_qty, "stock_uom": ln.item.uom,
                      "current_rate": rate, "standard_cost": cost})
    out = b.output_qty
    return {"id": b.id, "product_id": b.product_id, "product": b.product.name, "version": b.version,
            "output_qty": out, "is_active": b.is_active, "notes": b.notes, "created_at": b.created_at, "lines": lines,
            "standard_material_cost": total,
            "standard_material_cost_per_packet": (total / out).quantize(Decimal("0.0001")) if out else 0}


@router.get("/boms")
def boms(product_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(require(*READ_STOCK))):
    stmt = select(Bom).order_by(Bom.product_id, Bom.version.desc())
    if product_id:
        stmt = stmt.where(Bom.product_id == product_id)
    return [bom_out(db, b) for b in db.scalars(stmt)]


class BomLineIn(BaseModel):
    item_id: int
    qty: Decimal
    uom: str | None = None


class BomIn(BaseModel):
    product_id: int
    output_qty: Decimal
    lines: list[BomLineIn]
    notes: str | None = None


@router.post("/boms")
def create_bom(body: BomIn, db: Session = Depends(get_db), user: User = Depends(require(*PRODUCTION))):
    b = production.save_bom(db, user, body.product_id, body.output_qty, [l.model_dump() for l in body.lines], body.notes)
    db.commit()
    return bom_out(db, b)


# --------------------------------------------------------------------------- settings
EDITABLE = ("company_name", "company_address", "company_gstin", "variance_tolerance_pct", "packaging_wastage_pct",
            "high_outstanding_pct")


@router.get("/settings")
def settings(db: Session = Depends(get_db), _: User = Depends(current_user)):
    keys = EDITABLE + ("company_state", "company_state_code", "valuation_method", "demo_mode")
    return {k: get_setting(db, k) for k in keys}


@router.put("/settings")
def update_settings(body: dict, db: Session = Depends(get_db), user: User = Depends(require("owner", "admin"))):
    before = {k: get_setting(db, k) for k in body if k in EDITABLE}
    for k, v in body.items():
        if k in EDITABLE:
            set_setting(db, k, str(v))
    audit(db, user, "EDIT", "settings", None, "Settings changed", "settings", before=before,
          after={k: v for k, v in body.items() if k in EDITABLE})
    db.commit()
    return settings(db, user)
