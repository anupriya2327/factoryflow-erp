"""End-to-end through the HTTP API, as each role, including permissions and exports."""
from conftest import login


def ids(client, h):
    items = {i["code"]: i["id"] for i in client.get("/api/items", headers=h).json()}
    custs = {c["code"]: c["id"] for c in client.get("/api/customers", headers=h).json()}
    sups = {s["code"]: s["id"] for s in client.get("/api/suppliers", headers=h).json()}
    return items, custs, sups


def test_benchmark_through_the_api(client, auth):
    items, custs, sups = ids(client, auth["admin"])
    prod, sa, sb, admin = auth["production"], auth["salesman.a"], auth["salesman.b"], auth["admin"]
    # 1 purchase
    r = client.post("/api/purchases", headers=prod, json={"supplier_id": sups["SUP-FLOUR"], "lines": [
        {"item_id": items["FLOUR"], "qty": "60", "uom": "kg", "rate": "45"}]})
    assert r.status_code == 200, r.text
    # 2 start run, issuing oil in millilitres to exercise conversion
    r = client.post("/api/production/runs/start", headers=prod, json={"product_id": items["MUR200"], "batches": 1, "issues": [
        {"item_id": items["FLOUR"], "used_qty": "40", "uom": "kg"}, {"item_id": items["OIL"], "used_qty": "10500", "uom": "ml"},
        {"item_id": items["SPICE"], "used_qty": "1200", "uom": "g"}]})
    assert r.status_code == 200, r.text
    run_id = r.json()["id"]
    # 3 complete
    r = client.post(f"/api/production/runs/{run_id}/complete", headers=prod, json={"actual_output": "188", "issues": [
        {"item_id": items["POUCH200"], "used_qty": "188", "damaged_qty": "6"}, {"item_id": items["CARTON20"], "used_qty": "9"}]})
    run = r.json()
    assert run["yield_variance_pct"] == "-6.00" and run["yield_flagged"] is True
    oil = next(c for c in run["consumptions"] if c["item"] == "Cooking oil")
    assert oil["variance_pct"] == "5.00" and oil["flag"] == "EXCESS"
    # 4 salesman A order (mobile)
    r = client.post("/api/orders", headers=sa, json={"customer_id": custs["RET-A"], "lines": [{"item_id": items["MUR200"], "qty": "150"}]})
    oid = r.json()["id"]
    # 5 approve + invoice + dispatch
    detail = client.get(f"/api/orders/{oid}", headers=admin).json()
    assert detail["stock_check"]["sufficient"] is True
    inv = client.post(f"/api/orders/{oid}/approve-and-invoice", headers=admin).json()
    assert (inv["taxable"], inv["cgst"], inv["sgst"], inv["igst"], inv["total"]) == ("7500.00", "187.50", "187.50", "0.00", "7875")
    inv = client.post(f"/api/invoices/{inv['id']}/dispatch", headers=admin, json={"vehicle_no": "TN45 AB 1234"}).json()
    assert inv["dispatch_status"] == "DISPATCHED"
    stock = {s["code"]: s["balance"] for s in client.get("/api/stock", headers=admin).json()["items"]}
    assert (stock["FLOUR"], stock["OIL"], stock["POUCH200"], stock["CARTON20"], stock["MUR200"]) == ("120.000", "19.500", "306.000", "21.000", "88.000")
    # 6 distributor B: shortage, approval refused, IGST preview
    oid_b = client.post("/api/orders", headers=sb, json={"customer_id": custs["DIST-B"], "lines": [{"item_id": items["MUR200"], "qty": "120"}]}).json()["id"]
    chk = client.get(f"/api/orders/{oid_b}", headers=admin).json()["stock_check"]
    assert chk["lines"][0]["shortage"] == "32.000" and chk["supply_type"] == "INTER" and chk["tax_preview"]["igst"] == "300.00"
    r = client.post(f"/api/orders/{oid_b}/approve", headers=admin)
    assert r.status_code == 409 and "short by 32" in r.json()["detail"]
    # 7 payment
    p = client.post("/api/payments", headers=admin, json={"customer_id": custs["RET-A"], "amount": "4000", "mode": "NEFT"}).json()
    assert p["customer_outstanding"] == "3875.00"
    # 8 overheads
    client.post("/api/production/overheads", headers=prod, json={"category": "LABOUR", "amount": "1200", "run_id": run_id})
    c = client.post("/api/production/overheads", headers=prod, json={"category": "GAS_POWER", "amount": "600", "run_id": run_id}).json()["cost"]
    assert c["total_cost"] == "5855.00" and c["cost_per_packet_rounded"] == "31.14"
    # 9 reports in all formats
    for key in ("sales-register", "gst-summary", "stock-summary", "production", "costing", "outstanding", "audit"):
        assert client.get(f"/api/reports/{key}", headers=auth["auditor"]).status_code == 200
    r = client.get("/api/reports/sales-register?format=xlsx", headers=auth["auditor"])
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats") and r.content[:2] == b"PK"
    assert client.get("/api/reports/gst-summary?format=pdf", headers=auth["auditor"]).content[:4] == b"%PDF"
    assert b"7500.00" in client.get("/api/reports/sales-register?format=csv", headers=auth["auditor"]).content
    assert client.get(f"/api/invoices/{inv['id']}/pdf", headers=auth["auditor"]).content[:4] == b"%PDF"
    share = client.get(f"/api/invoices/{inv['id']}/share", headers=admin).json()
    assert client.get(share["link"].split("testserver")[1]).content[:4] == b"%PDF"
    checks = client.get("/api/demo/benchmark/checks", headers=auth["owner"]).json()
    # the guided-steps counter is not used here, but every live check must still pass
    assert checks["passed"] == checks["total"], [c for c in checks["checks"] if not c["pass"]]


def test_role_restrictions(client, auth):
    items, custs, sups = ids(client, auth["admin"])
    assert client.get("/api/orders").status_code == 401
    assert client.post("/api/orders/1/approve", headers=auth["salesman.a"]).status_code == 403
    assert client.post("/api/purchases", headers=auth["auditor"], json={"supplier_id": 1, "lines": []}).status_code == 403
    assert client.post("/api/purchases", headers=auth["salesman.a"], json={"supplier_id": 1, "lines": []}).status_code == 403
    assert client.get("/api/orders", headers=auth["production"]).status_code == 403
    assert client.get("/api/dashboard", headers=auth["salesman.a"]).status_code == 403
    assert client.get("/api/reports/sales-register", headers=auth["production"]).status_code == 403
    assert client.post("/api/demo/reset", headers=auth["auditor"], json={"confirm": "RESET"}).status_code == 403
    # salesman sees only own customers and orders
    mine = client.get("/api/customers", headers=auth["salesman.a"]).json()
    assert [c["code"] for c in mine] == ["RET-A"]
    oid = client.post("/api/orders", headers=auth["salesman.b"], json={"customer_id": custs["DIST-B"],
                      "lines": [{"item_id": items["MUR200"], "qty": "1"}]}).json()["id"]
    assert client.get(f"/api/orders/{oid}", headers=auth["salesman.a"]).status_code == 403
    assert client.get("/api/orders", headers=auth["salesman.a"]).json() == []


def test_admin_edit_is_audited_with_before_and_after(client, auth):
    items, custs, _ = ids(client, auth["admin"])
    o = client.post("/api/orders", headers=auth["salesman.a"], json={"customer_id": custs["RET-A"],
                    "lines": [{"item_id": items["MUR200"], "qty": "10"}]}).json()
    r = client.put(f"/api/orders/{o['id']}", headers=auth["admin"], json={"lines": [{"line_id": o["lines"][0]["id"], "qty": "12", "rate": "48"}]})
    assert r.status_code == 200 and r.json()["lines"][0]["qty"] == "12"
    log = client.get(f"/api/audit?entity_ref={o['number']}", headers=auth["auditor"]).json()
    edit = next(a for a in log if a["action"] == "EDIT")
    assert edit["user"] == "admin" and '"qty": "10' in edit["before"] and '"qty": "12"' in edit["after"]


def test_demo_reset_requires_confirmation(client, auth):
    assert client.post("/api/demo/reset", headers=auth["owner"], json={"confirm": "yes"}).status_code == 422
    r = client.post("/api/demo/reset", headers=auth["owner"], json={"confirm": "RESET", "with_history": False})
    assert r.status_code == 200
    h = login(client, "owner", "owner123")
    assert client.get("/api/dashboard", headers=h).status_code == 200


def test_dashboard_and_alerts_come_from_data(client, auth):
    d = client.get("/api/dashboard", headers=auth["owner"]).json()
    assert d["kpis"]["revenue"] == "0.00"  # nothing sold yet this month
    for n in range(1, 9):
        assert client.post(f"/api/demo/benchmark/step/{n}", headers=auth["admin"]).status_code == 200
    d = client.get("/api/dashboard", headers=auth["owner"]).json()
    assert d["kpis"]["revenue"] == "7500.00" and float(d["kpis"]["production_volume"]) == 188
    assert d["kpis"]["receivables"] == "3875.00"
    rules = {a["rule"] for a in client.get("/api/alerts", headers=auth["owner"]).json()}
    assert {"LOW_YIELD", "EXCESS_CONSUMPTION", "INSUFFICIENT_FOR_ORDER", "LOW_STOCK", "PACKAGING_WASTAGE"} <= rules
