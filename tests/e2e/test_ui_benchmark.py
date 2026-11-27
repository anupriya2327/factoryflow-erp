"""End-to-end UI test: the whole section 5 benchmark through the browser, as each role.

Needs the app running (single server on :8000, or set E2E_BASE_URL) in demo mode:
    cd backend && uvicorn app.main:app --port 8000
    pytest tests/e2e -q
It resets the demo database first, then runs the same scenes the demo video records.
"""
import os
import sys

import pytest
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import demo_flow as flow  # noqa: E402

BASE = os.environ.get("E2E_BASE_URL", "http://127.0.0.1:8000")
MOBILE = {"s06_salesman_a", "s08_salesman_b"}


@pytest.fixture(scope="module")
def browser():
    try:
        flow.api_login(BASE, "owner", "owner123")
    except Exception:
        pytest.skip(f"FactoryFlow is not running at {BASE}")
    flow.reset_demo(BASE)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chromium")  # full headless Chrome: has the built-in PDF viewer
        yield b
        b.close()


@pytest.mark.parametrize("scene", list(flow.DESKTOP_SCENES))
def test_scene(browser, scene):
    user, fn = flow.DESKTOP_SCENES[scene]
    vp = {"width": 412, "height": 892} if scene in MOBILE else {"width": 1440, "height": 900}
    ctx = browser.new_context(viewport=vp, accept_downloads=True)
    ctx.add_init_script(flow.session_script(BASE, user))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
    try:
        fn(flow.Director(page, BASE, fast=True))
    finally:
        ctx.close()
    assert not errors, errors
