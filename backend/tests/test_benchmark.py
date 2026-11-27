"""Section 5 benchmark, run through the service layer from a clean database."""
from decimal import Decimal as D

from app import benchmark
from app.services import costing, inventory, receivables
from conftest import TODAY


def test_all_section5_checks_pass(db):
    benchmark.run_all(db, TODAY)
    db.commit()
    failed = [c for c in benchmark.checks(db) if not c["pass"]]
    assert not failed, failed


def test_step_by_step_values(db):
    item = lambda code: benchmark._item(db, code)
    bal = lambda code: inventory.balance(db, item(code).id)
    benchmark.run_step(db, 1, TODAY)
    assert bal("FLOUR") == 160
    assert inventory.average_rate(db, item("FLOUR").id) == D("43.125")  # (4200 + 2700) / 160
    benchmark.run_step(db, 2, TODAY)
    run = benchmark._run(db)
    assert run.status == "IN_PROGRESS" and bal("FLOUR") == 120 and bal("OIL") == D("19.5")
    assert bal("MUR200") == 50  # nothing produced yet
    benchmark.run_step(db, 3, TODAY)
    assert bal("MUR200") == 238 and bal("POUCH200") == 306 and bal("CARTON20") == 21
    cons = {c.item.code: c for c in run.consumptions}
    assert cons["OIL"].variance_pct == D("5.00") and cons["OIL"].flag == "EXCESS"
    assert cons["FLOUR"].flag == "OK" and cons["SPICE"].flag == "OK"
    assert cons["POUCH200"].actual_qty == 194 and cons["POUCH200"].damaged_qty == 6
    assert run.yield_variance_pct == D("-6.00") and run.yield_flagged
    assert run.material_cost == D("4055.00")
    for n in (4, 5):
        benchmark.run_step(db, n, TODAY)
    assert bal("MUR200") == 88
    benchmark.run_step(db, 6, TODAY)
    chk = benchmark.sales.stock_check(db, benchmark._order(db, "DIST-B"))
    assert chk["lines"][0]["shortage"] == 32 and chk["supply_type"] == "INTER"
    assert chk["lines"][0]["batches_to_produce"] == 1
    benchmark.run_step(db, 7, TODAY)
    assert receivables.customer_outstanding(db, benchmark._cust(db, "RET-A").id)["outstanding"] == D("3875.00")
    benchmark.run_step(db, 8, TODAY)
    c = costing.run_cost(db, run)
    assert c["total_cost"] == D("5855.00") and c["cost_per_packet_rounded"] == D("31.14")
    assert c["margin_per_packet"] == D("18.86")


def test_fefo_dispatch_takes_the_opening_batch_first(db):
    benchmark.run_all(db, TODAY)
    from app.models import DispatchLine
    lines = db.query(DispatchLine).all()
    picked = {l.batch.batch_no: l.qty for l in lines}
    assert picked["MUR200-OPENING"] == 50  # older expiry goes first
    assert sum(picked.values()) == 150
