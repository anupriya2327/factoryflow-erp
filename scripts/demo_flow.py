"""Browser automation for the section 5 walkthrough.

Each scene drives the real React UI against the real FastAPI backend and asserts what
the screen shows. It is shared by:
  * scripts/record_demo.py  - records each scene as video, paced to the narration
  * tests/e2e/test_ui_benchmark.py - runs the same scenes fast, as an end-to-end test
"""
from __future__ import annotations

import json
import re
import time
import urllib.request

from playwright.sync_api import Page, expect

# A visible cursor and click ripple, injected into every page, so viewers can follow the actions.
CURSOR_JS = """
(() => {
  if (window.__ffCursor || !(document.contentType || '').includes('html')) return; window.__ffCursor = true;
  const add = () => {
    const c = document.createElement('div');
    c.id = '__cursor';
    c.style.cssText = 'position:fixed;left:0;top:0;width:22px;height:22px;margin:-3px 0 0 -3px;z-index:2147483647;pointer-events:none;transition:transform .18s ease-out;transform:translate(-100px,-100px)';
    c.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M3 2l7 19 2.6-7.6L20 11z" fill="#0B1F3A" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.body.appendChild(c);
    document.addEventListener('mousemove', e => { c.style.transform = `translate(${e.clientX}px, ${e.clientY}px)`; }, true);
    document.addEventListener('mousedown', e => {
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;left:${e.clientX - 18}px;top:${e.clientY - 18}px;width:36px;height:36px;border-radius:50%;border:3px solid #0E9F9A;z-index:2147483646;pointer-events:none;opacity:.9;transition:all .45s ease-out`;
      document.body.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.8)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 500);
    }, true);
  };
  if (document.body) add(); else document.addEventListener('DOMContentLoaded', add);
})();
"""


def api_login(base: str, username: str, password: str) -> dict:
    req = urllib.request.Request(f"{base}/api/auth/login", data=json.dumps({"username": username, "password": password}).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def api_get(base: str, token: str, path: str):
    req = urllib.request.Request(f"{base}/api{path}", headers={"Authorization": f"Bearer {token}"})
    return json.loads(urllib.request.urlopen(req).read())


PASSWORDS = {"owner": "owner123", "admin": "admin123", "salesman.a": "sales123", "salesman.b": "sales123",
             "production": "prod123", "auditor": "audit123"}


def session_script(base: str, username: str | None) -> str:
    """Init script that signs the browser in (real token from the API) before the app loads."""
    if not username:
        return "try { localStorage.removeItem('ff_token'); localStorage.removeItem('ff_user'); } catch (e) {}"
    r = api_login(base, username, PASSWORDS[username])
    return (f"try {{ if (!sessionStorage.getItem('__ff_init')) {{ sessionStorage.setItem('__ff_init','1');"
            f"localStorage.setItem('ff_token', {json.dumps(r['token'])}); localStorage.setItem('ff_user', {json.dumps(json.dumps(r['user']))}); }} }} catch (e) {{}}")


class Director:
    """Paces actions: slow and visible when recording, fast in tests."""

    def __init__(self, page: Page, base: str, fast: bool = False):
        self.page, self.base, self.fast = page, base, fast

    def hold(self, seconds: float):
        self.page.wait_for_timeout(100 if self.fast else int(seconds * 1000))

    def go(self, path: str, settle: float = 1.0):
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("networkidle")
        self.hold(settle)

    def move_to(self, locator):
        if self.fast:
            return
        box = locator.bounding_box()
        if box:
            self.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=12)
            self.hold(0.25)

    def click(self, locator, after: float = 0.6):
        locator.wait_for(state="visible")
        try:
            locator.scroll_into_view_if_needed(timeout=3000)
        except Exception:
            pass  # fixed-position elements (e.g. the phone's bottom bar) are already in view
        self.move_to(locator)
        try:
            locator.click(timeout=8000)
        except Exception:
            # under heavy recording load the "stable" check can time out on an element that is not moving
            locator.click(force=True)
        self.page.wait_for_load_state("networkidle")
        self.hold(after)

    def type(self, locator, text: str, after: float = 0.4):
        locator.scroll_into_view_if_needed()
        self.move_to(locator)
        locator.click()
        locator.fill("")
        if self.fast:
            locator.fill(text)
        else:
            locator.press_sequentially(text, delay=110)
        self.hold(after)

    def select(self, locator, label_contains: str, after: float = 0.6):
        self.move_to(locator)
        value = locator.evaluate(
            "(el, t) => { const o = [...el.options].find(o => o.text.includes(t)); return o ? o.value : null }", label_contains)
        assert value is not None, f"option containing {label_contains!r} not found"
        locator.select_option(value)
        self.page.wait_for_load_state("networkidle")
        self.hold(after)

    def scroll(self, dy: int, steps: int = 8, after: float = 0.5):
        if self.fast:
            self.page.mouse.wheel(0, dy)
            return
        for _ in range(steps):
            self.page.mouse.wheel(0, dy / steps)
            self.page.wait_for_timeout(60)
        self.hold(after)

    def show(self, locator, after: float = 1.0):
        """Scroll an element into view and point at it."""
        locator.scroll_into_view_if_needed()
        self.move_to(locator)
        self.hold(after)

    def top(self):
        self.page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        self.hold(0.6)


# --------------------------------------------------------------------------- scenes
def s02_login_dashboard(d: Director):
    d.go("/login", 1.5)
    d.click(d.page.get_by_test_id("demo-login-owner"), 1.0)
    expect(d.page.get_by_test_id("kpis")).to_be_visible()
    d.hold(4)
    d.show(d.page.get_by_test_id("kpi-receivables"), 2)
    d.scroll(520, after=3)
    d.show(d.page.get_by_test_id("dashboard-alerts"), 3)
    d.scroll(520, after=3)
    expect(d.page.get_by_text("Murukku 200 g").first).to_be_visible()


def s03_purchase(d: Director):
    d.go("/purchases", 1.5)
    d.click(d.page.get_by_test_id("new-purchase"), 0.8)
    d.select(d.page.locator("select").first, "Flour Mill", 0.4)
    d.select(d.page.get_by_test_id("pl-item-0"), "Flour")
    d.type(d.page.get_by_test_id("pl-qty-0"), "60")
    d.type(d.page.get_by_test_id("pl-rate-0"), "45", 1.0)
    d.click(d.page.get_by_test_id("save-purchase"), 1.5)
    expect(d.page.get_by_test_id("toast").first).to_contain_text("received into stock")
    d.hold(2)
    d.go("/inventory", 1.0)
    flour = d.page.get_by_test_id("bal-FLOUR")
    expect(flour).to_have_text("160 kg")
    d.show(flour, 4)


def s04_start_run(d: Director):
    d.go("/boms", 2)
    expect(d.page.get_by_test_id("bom-Murukku 200 g")).to_be_visible()
    d.show(d.page.get_by_test_id("bom-Murukku 200 g"), 5)
    d.go("/production/new", 1)
    d.select(d.page.get_by_test_id("run-product"), "Murukku")
    expect(d.page.get_by_test_id("expected-output")).to_have_text("200 packets")
    d.hold(1.5)
    d.type(d.page.get_by_test_id("issue-Flour"), "40")
    d.type(d.page.get_by_test_id("issue-Cooking oil"), "10.5", 1.2)
    d.type(d.page.get_by_test_id("issue-Salt and spice mix"), "1.2", 2.0)
    expect(d.page.get_by_text("+5.00%")).to_be_visible()
    d.show(d.page.get_by_text("+5.00%"), 2)
    d.click(d.page.get_by_test_id("start-run"), 2)
    expect(d.page.get_by_text("IN PROGRESS").first).to_be_visible()


def _open_murukku_run(d: Director):
    d.go("/production", 1)
    d.click(d.page.get_by_role("row").filter(has_text="MUR200-").first, 1)


def s05_complete_run(d: Director):
    _open_murukku_run(d)
    d.show(d.page.get_by_test_id("actual-output"), 1)
    d.type(d.page.get_by_test_id("actual-output"), "188")
    d.type(d.page.get_by_test_id("used-200 g pouch"), "188")
    d.type(d.page.get_by_test_id("damaged-200 g pouch"), "6")
    d.type(d.page.get_by_test_id("used-Carton (holds 20 packets)"), "9", 1.0)
    d.click(d.page.get_by_test_id("complete-run"), 1.5)
    expect(d.page.get_by_test_id("yield-variance")).to_have_text("-6.00%")
    d.top()
    d.hold(3)
    d.show(d.page.get_by_test_id("yield-variance"), 3)
    table = d.page.get_by_test_id("consumption")
    expect(table).to_contain_text("+5.00%")
    expect(table).to_contain_text("EXCESS")
    d.show(table.get_by_text("EXCESS"), 4)
    d.show(table.get_by_role("row").filter(has_text="200 g pouch"), 3)


def s06_salesman_a(d: Director):
    d.go("/m/order", 2)
    d.click(d.page.get_by_test_id("customer-RET-A"), 1.2)
    d.type(d.page.get_by_test_id("qty-MUR200"), "150", 1.5)
    expect(d.page.get_by_test_id("order-total")).to_have_text("₹7,500.00")
    d.hold(2)
    d.click(d.page.get_by_test_id("submit-order"), 1.5)
    expect(d.page.get_by_test_id("order-confirmation")).to_contain_text("Order submitted")
    d.hold(4)


def s07_admin_invoice(d: Director):
    d.go("/orders", 1.5)
    d.click(d.page.get_by_test_id("orders-table").get_by_role("row").filter(has_text="Retailer A").first, 1.5)
    expect(d.page.get_by_test_id("stock-ok")).to_be_visible()
    d.show(d.page.get_by_test_id("stock-ok"), 2.5)
    d.show(d.page.get_by_test_id("tax-preview"), 2)
    d.click(d.page.get_by_test_id("approve-invoice"), 2)
    expect(d.page.get_by_test_id("invoice-total")).to_have_text("₹7,875.00")
    d.show(d.page.get_by_test_id("invoice-totals"), 4.5)
    # Open the invoice PDF the way the customer receives it (the signed share link).
    inv_id = int(re.search(r"/invoices/(\d+)", d.page.url).group(1))
    token = d.page.evaluate("localStorage.getItem('ff_token')")
    link = api_get(d.base, token, f"/invoices/{inv_id}/share")["link"]
    invoice_url = d.page.url
    d.page.goto(link)
    d.hold(5.5)
    d.page.goto(invoice_url)
    d.page.wait_for_load_state("networkidle")
    d.hold(1)
    d.click(d.page.get_by_test_id("dispatch"), 1)
    d.type(d.page.get_by_test_id("vehicle"), "TN45 AB 1234", 0.6)
    d.click(d.page.get_by_test_id("confirm-dispatch"), 2)
    expect(d.page.get_by_text("First expiry first out", exact=False).first).to_be_visible()
    d.show(d.page.get_by_text("MUR200-OPENING"), 3)


def s08_salesman_b(d: Director):
    d.go("/m/order", 1.5)
    d.click(d.page.get_by_test_id("customer-DIST-B"), 1.0)
    expect(d.page.get_by_test_id("product-MUR200")).to_contain_text("88 available")
    d.show(d.page.get_by_test_id("product-MUR200"), 1.5)
    d.type(d.page.get_by_test_id("qty-MUR200"), "120", 1.5)
    d.click(d.page.get_by_test_id("submit-order"), 1.5)
    expect(d.page.get_by_test_id("order-confirmation")).to_contain_text("Order submitted")
    d.hold(2)


def s09_shortage(d: Director):
    d.go("/orders", 1)
    d.click(d.page.get_by_test_id("orders-table").get_by_role("row").filter(has_text="Distributor B").first, 1.5)
    expect(d.page.get_by_test_id("stock-short")).to_be_visible()
    expect(d.page.get_by_test_id("shortage")).to_have_text("32 packets")
    d.show(d.page.get_by_test_id("shortage"), 3)
    expect(d.page.get_by_test_id("approve-invoice")).to_be_disabled()
    d.show(d.page.get_by_test_id("approve-invoice"), 2)
    expect(d.page.get_by_test_id("tax-preview")).to_contain_text("₹300.00")
    d.show(d.page.get_by_test_id("tax-preview"), 2.5)
    d.go("/alerts", 1)
    d.show(d.page.get_by_text("cannot be fully dispatched").first, 2.5)


def s10_payment(d: Director):
    d.go("/receivables", 1.5)
    d.click(d.page.get_by_test_id("record-payment"), 0.8)
    d.select(d.page.get_by_test_id("pay-customer"), "Retailer A")
    d.type(d.page.get_by_test_id("pay-amount"), "4000", 0.6)
    d.select(d.page.locator("select").nth(1), "NEFT")
    d.click(d.page.get_by_test_id("save-payment"), 1.5)
    expect(d.page.get_by_test_id("toast").first).to_contain_text("₹3,875.00")
    d.hold(2)
    row = d.page.get_by_test_id("ageing").get_by_role("row").filter(has_text="Retailer A")
    expect(row).to_contain_text("₹3,875.00")
    d.show(row, 2.5)


def s11_costing(d: Director):
    _open_murukku_run(d)
    d.show(d.page.get_by_test_id("cost-buildup"), 1)
    d.select(d.page.get_by_test_id("oh-category"), "Labour", 0.3)
    d.type(d.page.get_by_test_id("oh-amount"), "1200")
    d.click(d.page.get_by_test_id("add-overhead"), 1.2)
    d.select(d.page.get_by_test_id("oh-category"), "Gas", 0.3)
    d.type(d.page.get_by_test_id("oh-amount"), "600")
    d.click(d.page.get_by_test_id("add-overhead"), 1.5)
    expect(d.page.get_by_test_id("cost-buildup")).to_contain_text("₹5,855.00")
    d.show(d.page.get_by_test_id("cost-buildup"), 3)
    d.top()
    expect(d.page.get_by_test_id("cost-per-packet")).to_have_text("₹31.14")
    d.show(d.page.get_by_test_id("cost-per-packet"), 2.5)
    d.go("/costing", 3)


def s12_inventory(d: Director):
    d.go("/inventory", 1.5)
    for code, text in (("FLOUR", "120 kg"), ("OIL", "19.5 L"), ("SPICE", "3.8 kg"), ("POUCH200", "306 pcs"),
                       ("CARTON20", "21 pcs"), ("MUR200", "88 packets")):
        expect(d.page.get_by_test_id(f"bal-{code}")).to_have_text(text)
    d.show(d.page.get_by_test_id("bal-OIL"), 2.5)
    d.show(d.page.get_by_test_id("bal-MUR200"), 2.5)
    d.click(d.page.get_by_test_id("stock-RAW").get_by_role("row").filter(has=d.page.get_by_test_id("bal-FLOUR")), 1.5)
    expect(d.page.get_by_test_id("report")).to_contain_text("PRODUCTION_ISSUE")
    d.show(d.page.get_by_test_id("report").get_by_text("PRODUCTION_ISSUE").first, 4)
    d.go("/batches", 1)
    d.click(d.page.get_by_test_id("batches").get_by_role("row").filter(has_text=re.compile(r"MUR200-\d")).first, 1.5)
    expect(d.page.get_by_test_id("batch-dispatches")).to_contain_text("Retailer A")
    d.show(d.page.get_by_test_id("trace-chain"), 3)
    d.show(d.page.get_by_test_id("batch-dispatches"), 2)
    d.go("/alerts", 1)
    d.show(d.page.get_by_text("Low stock: Cooking oil").first, 3)


def s13_reports(d: Director):
    d.go("/reports", 2.5)
    expect(d.page.get_by_test_id("report")).to_contain_text("7,500.00")
    d.click(d.page.get_by_test_id("report-gst-summary"), 3)
    d.scroll(700, after=2.5)
    d.top()
    d.click(d.page.get_by_test_id("report-production"), 3)
    d.click(d.page.get_by_test_id("report-outstanding"), 2)
    with d.page.expect_download():
        d.click(d.page.get_by_test_id("export-xlsx"), 1)
    d.go("/audit", 1.5)
    expect(d.page.get_by_test_id("audit")).to_contain_text("FF/2026")
    d.scroll(300, after=3)


def s14_checks(d: Director):
    d.go("/demo", 2)
    expect(d.page.get_by_text("15/15 pass")).to_be_visible()
    d.show(d.page.get_by_text("15/15 pass"), 2)
    d.scroll(500, after=3)
    d.go("/", 1.5)
    expect(d.page.get_by_test_id("kpi-revenue")).to_contain_text("₹7,500.00")
    d.hold(2)


DESKTOP_SCENES = {
    "s02_login_dashboard": (None, s02_login_dashboard),
    "s03_purchase": ("production", s03_purchase),
    "s04_start_run": ("production", s04_start_run),
    "s05_complete_run": ("production", s05_complete_run),
    "s06_salesman_a": ("salesman.a", s06_salesman_a),
    "s07_admin_invoice": ("admin", s07_admin_invoice),
    "s08_salesman_b": ("salesman.b", s08_salesman_b),
    "s09_shortage": ("admin", s09_shortage),
    "s10_payment": ("admin", s10_payment),
    "s11_costing": ("production", s11_costing),
    "s12_inventory": ("owner", s12_inventory),
    "s13_reports": ("auditor", s13_reports),
    "s14_checks": ("owner", s14_checks),
}


def reset_demo(base: str, with_history: bool = True):
    tok = api_login(base, "owner", PASSWORDS["owner"])["token"]
    req = urllib.request.Request(f"{base}/api/demo/reset", data=json.dumps({"confirm": "RESET", "with_history": with_history}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"})
    urllib.request.urlopen(req).read()
    time.sleep(0.5)
