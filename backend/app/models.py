"""FactoryFlow data model.

Design rules
------------
* Stock balances are never stored: they are SUM(stock_movements.qty) per item
  (and per batch for finished goods). Every movement points at its source
  document through (source_type, source_id, source_ref).
* All money and quantities use the exact ``Dec`` type (see database.py).
* Posted documents are never deleted: invoices are cancelled by a credit note,
  production runs by a reversing set of movements. Every change is written to
  audit_logs.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, Dec


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


# --------------------------------------------------------------------------- users & settings
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))  # owner | admin | salesman | production | auditor
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class Sequence(Base):
    """Document number counters, one per (document kind, financial year)."""
    __tablename__ = "sequences"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(20))
    fy: Mapped[str] = mapped_column(String(10))
    last: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (UniqueConstraint("name", "fy"),)


class UnitOfMeasure(Base):
    __tablename__ = "units"
    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    dimension: Mapped[str] = mapped_column(String(10))  # mass | volume | count | pack
    factor: Mapped[Decimal] = mapped_column(Dec)  # multiply to get base unit (kg / l / pcs)


# --------------------------------------------------------------------------- masters
class Item(Base):
    """Any stocked thing: raw material, packaging material or finished product."""
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    item_type: Mapped[str] = mapped_column(String(12))  # RAW | PACKAGING | FINISHED
    uom: Mapped[str] = mapped_column(ForeignKey("units.code"))  # stock-keeping unit
    reorder_level: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    hsn_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    gst_rate: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    # finished-goods attributes
    selling_price: Mapped[Decimal | None] = mapped_column(Dec, nullable=True)
    pack_size: Mapped[str | None] = mapped_column(String(20), nullable=True)
    units_per_carton: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shelf_life_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    customer_type: Mapped[str] = mapped_column(String(12))  # RETAILER | DISTRIBUTOR
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    state_code: Mapped[str] = mapped_column(String(2))
    state_name: Mapped[str] = mapped_column(String(40))
    address: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(100), nullable=True)
    credit_days: Mapped[int] = mapped_column(Integer, default=30)
    credit_limit: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    salesman_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class CustomerPrice(Base):
    """Optional customer-specific price; falls back to Item.selling_price."""
    __tablename__ = "customer_prices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    price: Mapped[Decimal] = mapped_column(Dec)
    __table_args__ = (UniqueConstraint("customer_id", "item_id"),)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    state_code: Mapped[str] = mapped_column(String(2), default="33")
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Bom(Base):
    __tablename__ = "boms"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    output_qty: Mapped[Decimal] = mapped_column(Dec)  # expected good packets per batch
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    product: Mapped[Item] = relationship()
    lines: Mapped[list["BomLine"]] = relationship(back_populates="bom", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("product_id", "version"),)


class BomLine(Base):
    __tablename__ = "bom_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    qty: Mapped[Decimal] = mapped_column(Dec)  # per batch, in `uom`
    uom: Mapped[str] = mapped_column(ForeignKey("units.code"))
    bom: Mapped[Bom] = relationship(back_populates="lines")
    item: Mapped[Item] = relationship()


# --------------------------------------------------------------------------- stock ledger
class Batch(Base):
    """Finished-goods batch (lot) with expiry, for traceability and FEFO dispatch."""
    __tablename__ = "batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_no: Mapped[str] = mapped_column(String(40), unique=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("production_runs.id"), nullable=True)
    mfg_date: Mapped[date] = mapped_column(Date)
    expiry_date: Mapped[date] = mapped_column(Date)
    qty_produced: Mapped[Decimal] = mapped_column(Dec)
    item: Mapped[Item] = relationship()


class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), index=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id"), nullable=True)
    qty: Mapped[Decimal] = mapped_column(Dec)  # signed, in the item's stock unit
    rate: Mapped[Decimal] = mapped_column(Dec)  # valuation rate per stock unit
    value: Mapped[Decimal] = mapped_column(Dec)  # signed, rupees
    movement_type: Mapped[str] = mapped_column(String(24))
    source_type: Mapped[str] = mapped_column(String(24))
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_ref: Mapped[str] = mapped_column(String(40))
    remarks: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    item: Mapped[Item] = relationship()
    batch: Mapped[Batch | None] = relationship()


class StockAdjustment(Base):
    __tablename__ = "stock_adjustments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    date: Mapped[date] = mapped_column(Date)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    qty: Mapped[Decimal] = mapped_column(Dec)
    reason: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


# --------------------------------------------------------------------------- purchases
class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    date: Mapped[date] = mapped_column(Date)
    supplier_invoice: Mapped[str | None] = mapped_column(String(40), nullable=True)
    taxable: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    tax: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    total: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    supplier: Mapped[Supplier] = relationship()
    lines: Mapped[list["PurchaseLine"]] = relationship(cascade="all, delete-orphan")


class PurchaseLine(Base):
    __tablename__ = "purchase_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    qty: Mapped[Decimal] = mapped_column(Dec)
    uom: Mapped[str] = mapped_column(ForeignKey("units.code"))
    rate: Mapped[Decimal] = mapped_column(Dec)  # per `uom`, excluding GST
    amount: Mapped[Decimal] = mapped_column(Dec)
    gst_rate: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    tax: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    item: Mapped[Item] = relationship()


# --------------------------------------------------------------------------- production
class ProductionRun(Base):
    __tablename__ = "production_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_no: Mapped[str] = mapped_column(String(40), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"))
    bom_version: Mapped[int] = mapped_column(Integer)
    date: Mapped[date] = mapped_column(Date)
    batches: Mapped[Decimal] = mapped_column(Dec)  # number of BOM batches
    expected_output: Mapped[Decimal] = mapped_column(Dec)
    actual_output: Mapped[Decimal] = mapped_column(Dec)
    scrap_qty: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))  # rejected packets
    yield_variance_pct: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    yield_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    material_cost: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    status: Mapped[str] = mapped_column(String(12), default="IN_PROGRESS")  # IN_PROGRESS | COMPLETED | REVERSED
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    product: Mapped[Item] = relationship()
    bom: Mapped[Bom] = relationship()
    operator: Mapped[User | None] = relationship()
    consumptions: Mapped[list["RunConsumption"]] = relationship(cascade="all, delete-orphan")


class RunConsumption(Base):
    __tablename__ = "run_consumptions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("production_runs.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    planned_qty: Mapped[Decimal] = mapped_column(Dec)  # BOM qty x batches, stock unit
    actual_qty: Mapped[Decimal] = mapped_column(Dec)  # total issued incl. damaged
    damaged_qty: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    rate: Mapped[Decimal] = mapped_column(Dec)  # weighted-average rate at issue
    value: Mapped[Decimal] = mapped_column(Dec)
    variance_qty: Mapped[Decimal] = mapped_column(Dec)
    variance_pct: Mapped[Decimal] = mapped_column(Dec)
    flag: Mapped[str] = mapped_column(String(12), default="OK")  # OK | EXCESS | UNDER
    item: Mapped[Item] = relationship()


class OverheadEntry(Base):
    """Labour / gas / power. Either charged to one run, or to a month and allocated."""
    __tablename__ = "overheads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[date] = mapped_column(Date)
    period: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    run_id: Mapped[int | None] = mapped_column(ForeignKey("production_runs.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(20))  # LABOUR | GAS_POWER | OTHER
    amount: Mapped[Decimal] = mapped_column(Dec)
    notes: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


# --------------------------------------------------------------------------- sales
class SalesOrder(Base):
    __tablename__ = "sales_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    client_uuid: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)  # offline idempotency
    salesman_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    order_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12), default="SUBMITTED")
    remarks: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reject_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    captured_offline: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    customer: Mapped[Customer] = relationship()
    salesman: Mapped[User] = relationship(foreign_keys=[salesman_id])
    lines: Mapped[list["SalesOrderLine"]] = relationship(cascade="all, delete-orphan")


class SalesOrderLine(Base):
    __tablename__ = "sales_order_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    qty: Mapped[Decimal] = mapped_column(Dec)  # in packets (stock unit)
    entered_qty: Mapped[Decimal] = mapped_column(Dec)
    entered_uom: Mapped[str] = mapped_column(String(10))
    rate: Mapped[Decimal] = mapped_column(Dec)  # per packet, before tax
    item: Mapped[Item] = relationship()


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    fy: Mapped[str] = mapped_column(String(10))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("sales_orders.id"), nullable=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    customer_name: Mapped[str] = mapped_column(String(100))
    customer_gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    place_of_supply: Mapped[str] = mapped_column(String(2))
    supply_type: Mapped[str] = mapped_column(String(6))  # INTRA | INTER
    taxable: Mapped[Decimal] = mapped_column(Dec)
    cgst: Mapped[Decimal] = mapped_column(Dec)
    sgst: Mapped[Decimal] = mapped_column(Dec)
    igst: Mapped[Decimal] = mapped_column(Dec)
    round_off: Mapped[Decimal] = mapped_column(Dec, default=Decimal(0))
    total: Mapped[Decimal] = mapped_column(Dec)
    status: Mapped[str] = mapped_column(String(12), default="POSTED")  # POSTED | CANCELLED
    dispatch_status: Mapped[str] = mapped_column(String(12), default="PENDING")  # PENDING | DISPATCHED
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    customer: Mapped[Customer] = relationship()
    lines: Mapped[list["InvoiceLine"]] = relationship(cascade="all, delete-orphan")


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    description: Mapped[str] = mapped_column(String(100))
    hsn_code: Mapped[str] = mapped_column(String(10))
    qty: Mapped[Decimal] = mapped_column(Dec)
    rate: Mapped[Decimal] = mapped_column(Dec)
    taxable: Mapped[Decimal] = mapped_column(Dec)
    gst_rate: Mapped[Decimal] = mapped_column(Dec)
    cgst: Mapped[Decimal] = mapped_column(Dec)
    sgst: Mapped[Decimal] = mapped_column(Dec)
    igst: Mapped[Decimal] = mapped_column(Dec)
    total: Mapped[Decimal] = mapped_column(Dec)
    item: Mapped[Item] = relationship()


class Dispatch(Base):
    __tablename__ = "dispatches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    date: Mapped[date] = mapped_column(Date)
    vehicle_no: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    invoice: Mapped[Invoice] = relationship()
    lines: Mapped[list["DispatchLine"]] = relationship(cascade="all, delete-orphan")


class DispatchLine(Base):
    __tablename__ = "dispatch_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dispatch_id: Mapped[int] = mapped_column(ForeignKey("dispatches.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id"), nullable=True)
    qty: Mapped[Decimal] = mapped_column(Dec)
    item: Mapped[Item] = relationship()
    batch: Mapped[Batch | None] = relationship()


class CreditNote(Base):
    __tablename__ = "credit_notes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(String(200))
    taxable: Mapped[Decimal] = mapped_column(Dec)
    cgst: Mapped[Decimal] = mapped_column(Dec)
    sgst: Mapped[Decimal] = mapped_column(Dec)
    igst: Mapped[Decimal] = mapped_column(Dec)
    total: Mapped[Decimal] = mapped_column(Dec)
    goods_returned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    invoice: Mapped[Invoice] = relationship()


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Dec)
    mode: Mapped[str] = mapped_column(String(12))  # CASH | UPI | NEFT | CHEQUE
    reference: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    customer: Mapped[Customer] = relationship()
    allocations: Mapped[list["PaymentAllocation"]] = relationship(cascade="all, delete-orphan")


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"))
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    amount: Mapped[Decimal] = mapped_column(Dec)
    invoice: Mapped[Invoice] = relationship()


# --------------------------------------------------------------------------- audit
class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    username: Mapped[str] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(30))
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entity_ref: Mapped[str | None] = mapped_column(String(40), nullable=True)
    summary: Mapped[str] = mapped_column(String(300))
    before: Mapped[str | None] = mapped_column(Text, nullable=True)
    after: Mapped[str | None] = mapped_column(Text, nullable=True)
