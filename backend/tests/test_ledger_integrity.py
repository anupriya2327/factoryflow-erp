"""Stock ledger rules: derived balances, no negative stock, traceability, reversals, idempotent sync."""
from decimal import Decimal as D

import pytest

from app import benchmark
from app.models import Item, StockMovement
from app.services import inventory, production, reports, sales
from app.services.common import BusinessError
from conftest import TODAY


def test_every_balance_equals_the_sum_of_its_movements(db):
    benchmark.run_all(db, TODAY)
    for it in db.query(Item).all():
        moves = db.query(StockMovement).filter_by(item_id=it.id).all()
        assert inventory.balance(db, it.id) == sum((D(m.qty) for m in moves), D(0))
        assert inventory.balance(db, it.id) >= 0


def test_every_movement_points_to_a_source_document(db):
    benchmark.run_all(db, TODAY)
    for m in db.query(StockMovement).all():
        assert m.source_type and m.source_ref
        if m.source_type != "OPENING":
            assert m.source_id is not None


def test_stock_summary_identity_opening_plus_receipts_minus_issues(db):
    benchmark.run_all(db, TODAY)
    rep = reports.stock_summary(db, TODAY.replace(day=1), TODAY)
    for sec in rep["sections"]:
        for r in sec["rows"]:
            assert r["opening"] + r["receipts"] - r["issues"] == r["closing"]
    flour = next(r for r in rep["sections"][0]["rows"] if r["code"] == "FLOUR")
    assert (flour["opening"], flour["receipts"], flour["issues"], flour["closing"]) == (100, 60, 40, 120)


def test_cannot_issue_more_than_stock(db):
    user = benchmark._u(db, "production")
    with pytest.raises(BusinessError) as e:
        production.start_run(db, user, product_id=benchmark._item(db, "MUR200").id, on=TODAY,
                             issues=[{"item_id": benchmark._item(db, "OIL").id, "used_qty": 31}])
    assert e.value.status == 409


def test_cannot_approve_order_beyond_available_stock(db):
    benchmark.run_all(db, TODAY)
    order = benchmark._order(db, "DIST-B")
    with pytest.raises(BusinessError) as e:
        sales.approve_order(db, benchmark._u(db, "admin"), order)
    assert e.value.status == 409 and "short by 32" in e.value.message


def test_reserved_stock_counts_against_later_orders(db):
    for n in range(1, 5):
        benchmark.run_step(db, n, TODAY)
    admin = benchmark._u(db, "admin")
    sales.approve_order(db, admin, benchmark._order(db, "RET-A"))  # 150 reserved, not yet dispatched
    o = sales.create_order(db, benchmark._u(db, "salesman.b"), customer_id=benchmark._cust(db, "DIST-B").id,
                           lines=[{"item_id": benchmark._item(db, "MUR200").id, "qty": 100}], on=TODAY)
    chk = sales.stock_check(db, o)
    assert chk["lines"][0]["available"] == 88 and chk["lines"][0]["shortage"] == 12


def test_cancelling_a_dispatched_invoice_issues_credit_note_and_returns_stock(db):
    benchmark.run_all(db, TODAY)
    inv = db.query(sales.Invoice).filter_by(customer_id=benchmark._cust(db, "RET-A").id).one()
    cn = sales.cancel_invoice(db, benchmark._u(db, "admin"), inv, "Wrong rate", TODAY)
    assert cn.total == D(7875) and cn.goods_returned
    assert inventory.balance(db, benchmark._item(db, "MUR200").id) == 238
    assert inv.status == "CANCELLED"
    # the invoice row is kept for the GST return; the credit note offsets it
    rep = reports.gst_summary(db, TODAY.replace(day=1), TODAY)
    assert len(rep["sections"][0]["rows"]) == 1 and len(rep["sections"][2]["rows"]) == 1
    assert rep["sections"][4]["rows"][0]["taxable"] == 0


def test_reversing_a_run_restores_materials(db):
    for n in (1, 2, 3):
        benchmark.run_step(db, n, TODAY)
    production.reverse_run(db, benchmark._u(db, "admin"), benchmark._run(db), "test")
    bal = lambda c: inventory.balance(db, benchmark._item(db, c).id)
    assert (bal("FLOUR"), bal("OIL"), bal("POUCH200"), bal("MUR200")) == (160, 30, 500, 50)


def test_offline_order_resync_is_idempotent(db):
    sa = benchmark._u(db, "salesman.a")
    args = dict(customer_id=benchmark._cust(db, "RET-A").id, on=TODAY, client_uuid="phone-1-abc", captured_offline=True,
                lines=[{"item_id": benchmark._item(db, "MUR200").id, "qty": 2, "uom": "ctn"}])
    o1 = sales.create_order(db, sa, **args)
    o2 = sales.create_order(db, sa, **args)
    assert o1.id == o2.id and o1.lines[0].qty == 40  # 2 cartons x 20 packets


def test_salesman_cannot_order_for_another_salesmans_customer(db):
    with pytest.raises(BusinessError):
        sales.create_order(db, benchmark._u(db, "salesman.a"), customer_id=benchmark._cust(db, "DIST-B").id,
                           lines=[{"item_id": benchmark._item(db, "MUR200").id, "qty": 1}], on=TODAY)


def test_invoice_numbers_are_sequential_per_financial_year(db):
    benchmark.run_all(db, TODAY)
    inv = db.query(sales.Invoice).one()
    assert inv.number == "FF/2026-27/0001" and inv.fy == "2026-27"


def test_monthly_overheads_are_allocated_by_output(db):
    from app.services import costing
    benchmark.run_all(db, TODAY)
    run = benchmark._run(db)
    production.add_overhead(db, benchmark._u(db, "admin"), category="OTHER", amount=376, on=TODAY)  # no run: monthly pool
    c = costing.run_cost(db, run)
    assert c["allocated_monthly_overhead"] == D("376.00")  # only run in the month
    assert c["total_cost"] == D("6231.00")
