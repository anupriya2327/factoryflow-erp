from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from app.services.common import BusinessError, financial_year, money
from app.services.sales import tax_line, tax_totals
from app.services.units import convert


def test_mass_and_volume_conversions_are_exact():
    assert convert("1200", "g", "kg") == D("1.2")
    assert convert("10.5", "l", "ml") == D("10500")
    assert convert("500", "ml", "l") == D("0.5")
    assert convert("0.001", "kg", "g") == D("1")


def test_cartons_of_packets_use_the_product_carton_size():
    murukku = SimpleNamespace(item_type="FINISHED", units_per_carton=20, uom="pkt")
    assert convert(3, "ctn", "pkt", murukku) == D(60)
    assert convert(150, "pkt", "ctn", murukku) == D("7.5")


def test_incompatible_units_are_rejected():
    with pytest.raises(BusinessError):
        convert(1, "kg", "l")
    with pytest.raises(BusinessError):
        convert(1, "ctn", "pcs", SimpleNamespace(item_type="PACKAGING", units_per_carton=None))


def test_intra_state_gst_splits_into_cgst_and_sgst():
    t = tax_line(150, 50, 5, "INTRA")
    assert (t["taxable"], t["cgst"], t["sgst"], t["igst"], t["total"]) == (D(7500), D("187.50"), D("187.50"), D(0), D(7875))


def test_inter_state_gst_is_igst():
    t = tax_line(120, 50, 5, "INTER")
    assert (t["taxable"], t["cgst"], t["sgst"], t["igst"]) == (D(6000), D(0), D(0), D(300))


def test_rounding_is_half_up_to_paisa_and_invoice_rounds_to_rupee():
    t = tax_line(3, "33.33", 5, "INTRA")  # taxable 99.99 -> 2.49975 -> 2.50 each
    assert t["cgst"] == D("2.50") and t["sgst"] == D("2.50")
    tot = tax_totals([t])
    assert tot["total"] == D(105) and tot["round_off"] == D("0.01")
    assert money("0.005") == D("0.01")


def test_no_float_drift_over_many_lines():
    lines = [tax_line(1, "0.10", 5, "INTRA") for _ in range(1000)]
    assert tax_totals(lines)["taxable"] == D("100.00")


def test_financial_year():
    from datetime import date
    assert financial_year(date(2026, 3, 31)) == "2025-26"
    assert financial_year(date(2026, 4, 1)) == "2026-27"
