"""Seed data.

``seed_master``   loads the section 5 master data exactly (plus users, customers, suppliers).
``seed_history``  adds an optional previous month of activity for a *different* product
                  (Mixture 200 g, with its own materials and customers) so the dashboard has a
                  month-on-month comparison. It never touches a benchmark item or customer, so
                  every section 5 figure is unaffected.
``run_benchmark`` executes the nine section 5 steps through the same service functions the
                  API uses (see benchmark.py).
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from .database import Base
from .models import Batch, Bom, BomLine, Customer, Item, Supplier, UnitOfMeasure, User
from .security import hash_password
from .services import inventory
from .services.common import set_setting
from .services.units import UNITS

DEMO_USERS = [
    ("owner", "owner123", "Owner (Managing Partner)", "owner"),
    ("admin", "admin123", "Factory Admin / Billing", "admin"),
    ("salesman.a", "sales123", "Salesman A", "salesman"),
    ("salesman.b", "sales123", "Salesman B", "salesman"),
    ("production", "prod123", "Production Supervisor", "production"),
    ("auditor", "audit123", "External Auditor (read-only)", "auditor"),
]


def reset_schema(engine) -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def _item(db, code, name, typ, uom, reorder, **kw) -> Item:
    it = Item(code=code, name=name, item_type=typ, uom=uom, reorder_level=Decimal(str(reorder)), **kw)
    db.add(it)
    db.flush()
    return it


def opening(db, item: Item, qty, rate, on: date, user, batch: Batch | None = None):
    inventory.receive(db, item, Decimal(str(qty)), Decimal(str(rate)), movement_type="OPENING",
                      source_type="OPENING", source_id=None, source_ref="OPENING-STOCK", on=on, user=user,
                      batch_id=batch.id if batch else None, remarks="Opening balance")


def opening_date(today: date) -> date:
    """Opening balances are dated the first day of the previous month."""
    first = today.replace(day=1)
    return (first - timedelta(days=1)).replace(day=1)


def seed_master(db: Session, today: date | None = None) -> dict:
    today = today or date.today()
    od = opening_date(today)
    for code, (name, dim, factor) in UNITS.items():
        db.add(UnitOfMeasure(code=code, name=name, dimension=dim, factor=factor or Decimal(0)))
    for k, v in {
        "company_name": "Kaveri Snacks & Sweets (Demo Co.)",
        "company_address": "Plot 7, Demo Industrial Estate, Tiruchirappalli, Tamil Nadu 620015",
        "company_gstin": "33AAACK0000A1Z5", "company_state": "Tamil Nadu", "company_state_code": "33",
        "variance_tolerance_pct": "3", "packaging_wastage_pct": "3", "high_outstanding_pct": "100",
        "valuation_method": "Moving weighted average", "demo_mode": "true",
    }.items():
        set_setting(db, k, v)
    users = {}
    for username, pw, name, role in DEMO_USERS:
        u = User(username=username, full_name=name, password_hash=hash_password(pw), role=role)
        db.add(u)
        users[username] = u
    db.flush()
    admin = users["admin"]

    for code, name, phone in (("SUP-FLOUR", "Sri Lakshmi Flour Mill (demo)", "0431-0000001"),
                              ("SUP-OIL", "Annai Oil Traders (demo)", "0431-0000002"),
                              ("SUP-PACK", "Packwell Pouches & Cartons (demo)", "0431-0000003"),
                              ("SUP-SPICE", "Cauvery Spices (demo)", "0431-0000004")):
        db.add(Supplier(code=code, name=name, state_code="33", phone=phone, gstin=None))

    # ---- section 5 master data (exact)
    flour = _item(db, "FLOUR", "Flour", "RAW", "kg", 50)
    oil = _item(db, "OIL", "Cooking oil", "RAW", "l", 20)
    spice = _item(db, "SPICE", "Salt and spice mix", "RAW", "kg", 2)
    pouch = _item(db, "POUCH200", "200 g pouch", "PACKAGING", "pcs", 300)
    carton = _item(db, "CARTON20", "Carton (holds 20 packets)", "PACKAGING", "pcs", 25)
    murukku = _item(db, "MUR200", "Murukku 200 g", "FINISHED", "pkt", 100, hsn_code="21069099",
                    gst_rate=Decimal("5"), selling_price=Decimal("50"), pack_size="200 g", units_per_carton=20,
                    shelf_life_days=90)
    bom = Bom(product_id=murukku.id, version=1, output_qty=Decimal("200"), is_active=True,
              notes="Section 5 benchmark recipe: one batch = 200 packets")
    for it, q in ((flour, "40"), (oil, "10"), (spice, "1.2"), (pouch, "200"), (carton, "10")):
        bom.lines.append(BomLine(item_id=it.id, qty=Decimal(q), uom=it.uom))
    db.add(bom)
    db.flush()

    opening(db, flour, 100, 42, od, admin)
    opening(db, oil, 30, 140, od, admin)
    opening(db, spice, 5, 200, od, admin)
    opening(db, pouch, 500, "2.50", od, admin)
    opening(db, carton, 30, 15, od, admin)
    ob = Batch(batch_no="MUR200-OPENING", item_id=murukku.id, run_id=None, mfg_date=od,
               expiry_date=od + timedelta(days=90), qty_produced=Decimal(50))
    db.add(ob)
    db.flush()
    # Assumption (README): opening finished goods valued at ₹30.00 per packet.
    opening(db, murukku, 50, 30, od, admin, ob)

    db.add_all([
        Customer(code="RET-A", name="Retailer A", customer_type="RETAILER", gstin="33AABCR1111A1Z1", state_code="33",
                 state_name="Tamil Nadu", address="Main Bazaar, Srirangam, Tiruchirappalli, Tamil Nadu",
                 phone="9800000001", credit_days=30, credit_limit=Decimal("20000"), salesman_id=users["salesman.a"].id),
        Customer(code="DIST-B", name="Distributor B", customer_type="DISTRIBUTOR", gstin="29AABCD2222B1Z2", state_code="29",
                 state_name="Karnataka", address="Industrial Area, Hosur Road, Bengaluru, Karnataka",
                 phone="9800000002", credit_days=45, credit_limit=Decimal("50000"), salesman_id=users["salesman.b"].id),
    ])
    db.flush()
    return {"users": users, "opening_date": od}


def seed_history(db: Session, today: date | None = None) -> None:
    """Previous month's activity for Mixture 200 g only (separate items and customers)."""
    from .models import Supplier as S
    from sqlalchemy import select
    from .services import production, purchasing, receivables, sales
    today = today or date.today()
    od = opening_date(today)
    users = {u.username: u for u in db.scalars(select(User))}
    admin, prod, sa = users["admin"], users["production"], users["salesman.a"]
    besan = _item(db, "BESAN", "Besan (gram flour)", "RAW", "kg", 20)
    gnut = _item(db, "GNUT", "Groundnut", "RAW", "kg", 5)
    gnoil = _item(db, "GNOIL", "Groundnut oil", "RAW", "l", 10)
    masala = _item(db, "MASALA", "Mixture masala", "RAW", "kg", 1)
    mpouch = _item(db, "POUCH-MIX", "Mixture 200 g pouch", "PACKAGING", "pcs", 150)
    mcarton = _item(db, "CARTON-MIX", "Mixture carton (20 packets)", "PACKAGING", "pcs", 10)
    mix = _item(db, "MIX200", "Mixture 200 g", "FINISHED", "pkt", 40, hsn_code="21069099", gst_rate=Decimal("5"),
                selling_price=Decimal("45"), pack_size="200 g", units_per_carton=20, shelf_life_days=60)
    bom = Bom(product_id=mix.id, version=1, output_qty=Decimal("200"), is_active=True, notes="Mixture standard batch")
    for it, q in ((besan, "30"), (gnut, "8"), (gnoil, "9"), (masala, "1"), (mpouch, "200"), (mcarton, "10")):
        bom.lines.append(BomLine(item_id=it.id, qty=Decimal(q), uom=it.uom))
    db.add(bom)
    db.add_all([
        Customer(code="RET-C", name="Sree Ganesh Stores", customer_type="RETAILER", gstin="33AABCS3333C1Z3",
                 state_code="33", state_name="Tamil Nadu", address="NSB Road, Tiruchirappalli", phone="9800000003",
                 credit_days=30, credit_limit=Decimal("10000"), salesman_id=sa.id),
        Customer(code="RET-D", name="Kannan Bakery", customer_type="RETAILER", gstin=None, state_code="33",
                 state_name="Tamil Nadu", address="Thillai Nagar, Tiruchirappalli", phone="9800000004",
                 credit_days=15, credit_limit=Decimal("5000"), salesman_id=sa.id),
    ])
    db.flush()
    sup = {s.code: s for s in db.scalars(select(S))}
    d = lambda day: od.replace(day=day)
    purchasing.create_purchase(db, prod, supplier_id=sup["SUP-FLOUR"].id, on=d(3), supplier_invoice="SLF/118",
                               lines=[{"item_id": besan.id, "qty": 60, "rate": 85}, {"item_id": gnut.id, "qty": 20, "rate": 120}])
    purchasing.create_purchase(db, prod, supplier_id=sup["SUP-OIL"].id, on=d(3), supplier_invoice="AOT/552",
                               lines=[{"item_id": gnoil.id, "qty": 20, "uom": "l", "rate": 180}])
    purchasing.create_purchase(db, prod, supplier_id=sup["SUP-SPICE"].id, on=d(4),
                               lines=[{"item_id": masala.id, "qty": 2000, "uom": "g", "rate": "0.25"}])
    purchasing.create_purchase(db, prod, supplier_id=sup["SUP-PACK"].id, on=d(4), supplier_invoice="PW/2231",
                               lines=[{"item_id": mpouch.id, "qty": 400, "rate": "2.20"}, {"item_id": mcarton.id, "qty": 20, "rate": 14}])
    run = production.start_run(db, prod, product_id=mix.id, on=d(8), batches=1,
                               issues=[{"item_id": besan.id, "used_qty": 30}, {"item_id": gnut.id, "used_qty": 8},
                                       {"item_id": gnoil.id, "used_qty": 9}, {"item_id": masala.id, "used_qty": 1}])
    production.complete_run(db, prod, run, actual_output=196,
                            issues=[{"item_id": mpouch.id, "used_qty": 196, "damaged_qty": 2},
                                    {"item_id": mcarton.id, "used_qty": 10}])
    production.add_overhead(db, prod, category="LABOUR", amount=1100, on=d(8), run_id=run.id)
    production.add_overhead(db, prod, category="GAS_POWER", amount=550, on=d(8), run_id=run.id)
    cust = {c.code: c for c in db.scalars(select(Customer))}
    for code, q, day, pay in (("RET-C", 100, 12, None), ("RET-D", 60, 20, "full")):
        o = sales.create_order(db, sa, customer_id=cust[code].id, lines=[{"item_id": mix.id, "qty": q}], on=d(day))
        sales.approve_order(db, admin, o)
        inv = sales.create_invoice(db, admin, o, on=d(day))
        sales.dispatch_invoice(db, admin, inv, on=d(day))
        if pay:
            receivables.record_payment(db, admin, customer_id=cust[code].id, amount=inv.total, on=d(day + 5),
                                       mode="UPI", reference="UPI-DEMO-001")
