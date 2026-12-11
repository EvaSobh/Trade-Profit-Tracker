"""Page tests: run the real Streamlit pages against a fake in-memory API."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import api  # noqa: E402

CUSTOMERS = [{"id": 1, "name": "Green Shop"}]
PRODUCTS = [{"id": 1, "name": "Rice", "display_name": "Rice", "unit": "box"}]
SUPPLIERS = [{"id": 1, "name": "Elviv"}]
STOCK = [{"group_name": "Food", "items": [{"product_id": 1, "in_stock": 20}]}]
PURCHASES = [{"id": 1, "date": "2026-11-01", "quantity": 30, "unit_cost": 10.0}]
SALES = [{"id": 1, "date": "2026-11-05", "quantity": 10, "unit_price": 15.0,
          "customer": {"id": 1}}]


@pytest.fixture
def fake_api(monkeypatch):
    posts = []
    data = {
        "/customers": CUSTOMERS, "/products": PRODUCTS, "/suppliers": SUPPLIERS,
        "/stock": STOCK, "/purchases": PURCHASES, "/sales": SALES,
        "/expenses/categories": ["Gas", "Rent"],
    }
    monkeypatch.setattr(api, "get", lambda path, **params: data[path])
    monkeypatch.setattr(api, "post", lambda path, body: posts.append((path, body)) or {})
    monkeypatch.setattr(st, "page_link", lambda *a, **k: None)  # no navigation in tests
    st.cache_data.clear()
    return posts


def open_page(name):
    at = AppTest.from_file(os.path.join(ROOT, "dashboard", "views", f"{name}.py"),
                           default_timeout=20)
    return at.run()


def toast_values(at):
    """Pop-up messages, or None when this Streamlit version's test tool can't see toasts."""
    return [t.value for t in at.toast] if hasattr(at, "toast") else None


def texts_of(at):
    return " ".join(c.value for c in at.caption) + " " + " ".join(w.value for w in at.warning)


# ---------------- sale page ----------------
def test_sale_shows_stock_cost_and_last_price(fake_api):
    at = open_page("sale")
    assert not at.exception
    assert "20" in texts_of(at) and "box" in texts_of(at)        # stock
    assert "$10.00" in texts_of(at)                              # average cost
    assert at.number_input(key="sale_u_0_1_1").value == 15.0     # last price prefilled
    assert at.button[0].disabled                                  # nothing typed yet


def test_sale_saves_once_and_resets(fake_api):
    at = open_page("sale")
    at.number_input(key="sale_q_0").set_value(5).run()
    assert not at.button[0].disabled
    at.button[0].click().run()
    assert len(fake_api) == 1
    path, body = fake_api[0]
    assert path == "/sales"
    assert body["quantity"] == 5 and body["unit_price"] == 15.0
    assert body["customer_id"] == 1 and body["product_id"] == 1
    toasts = toast_values(at)
    assert toasts is None or (toasts and "Green Shop" in toasts[0])  # quick pop-up message
    assert at.success                                             # message under the title
    assert at.number_input(key="sale_q_1").value == 0.0         # form is empty again
    assert at.button[0].disabled
    assert len(fake_api) == 1                                     # nothing sent twice
    # Even if a late second tap gets through, the empty form must not be sent again.
    try:
        at.button[0].click().run()
    except Exception:
        pass  # newer Streamlit refuses to click a disabled button, which is also fine
    assert len(fake_api) == 1


def test_saved_message_does_not_turn_prices_into_math(fake_api):
    at = open_page("sale")
    at.number_input(key="sale_q_0").set_value(5).run()
    at.button[0].click().run()
    shown = at.success[0].value
    assert shown.count("\\$") == 2                  # both dollar signs are escaped
    assert "$" not in shown.replace("\\$", "")      # none is left bare


def test_sale_quantity_survives_changing_the_shop(fake_api):
    at = open_page("sale")
    at.number_input(key="sale_q_0").set_value(3).run()
    at.selectbox(key="sale_c_0").set_value(1).run()               # touch the shop again
    assert at.number_input(key="sale_q_0").value == 3.0


def test_sale_blocks_more_than_stock(fake_api):
    at = open_page("sale")
    at.number_input(key="sale_q_0").set_value(21).run()
    assert at.button[0].disabled
    assert "المخزون" in texts_of(at)


def test_sale_below_cost_needs_confirmation(fake_api):
    at = open_page("sale")
    at.number_input(key="sale_q_0").set_value(2).run()
    at.number_input(key="sale_u_0_1_1").set_value(8.0).run()      # cost is 10
    assert at.button[0].disabled
    assert "$4.00" in texts_of(at)                                # (10-8)*2 loss shown
    at.checkbox(key="sale_ok_0_1_1").check().run()
    assert not at.button[0].disabled


# ---------------- purchase page ----------------
def test_purchase_saves_with_supplier(fake_api):
    at = open_page("purchase")
    assert not at.exception
    assert at.number_input(key="pur_u_0_1_1").value == 10.0       # last cost prefilled
    at.number_input(key="pur_q_0").set_value(12).run()
    at.button[0].click().run()
    path, body = fake_api[0]
    assert path == "/purchases"
    assert body["supplier_id"] == 1 and body["is_opening"] is False and body["quantity"] == 12
    toasts = toast_values(at)
    assert toasts is None or (toasts and "12" in toasts[0])


def test_purchase_opening_stock_has_no_supplier(fake_api):
    at = open_page("purchase")
    at.checkbox(key="pur_open_0").check().run()
    at.number_input(key="pur_q_0").set_value(4).run()
    at.number_input(key="pur_u_0_None_1").set_value(9.5).run()
    at.button[0].click().run()
    _, body = fake_api[0]
    assert body["supplier_id"] is None and body["is_opening"] is True


# ---------------- expense page ----------------
def test_expense_saves(fake_api):
    at = open_page("expense")
    assert not at.exception
    assert at.button[0].disabled
    at.number_input(key="exp_a_0").set_value(25.5).run()
    at.button[0].click().run()
    path, body = fake_api[0]
    assert path == "/expenses"
    assert body["category"] == "Gas" and body["amount"] == 25.5
    assert not toast_values(at) == []


def test_expense_new_category_needs_a_name(fake_api):
    at = open_page("expense")
    at.selectbox(key="exp_c_0").set_value("__new__").run()
    at.number_input(key="exp_a_0").set_value(5).run()
    assert at.button[0].disabled
    at.text_input(key="exp_new_0").set_value("Parking").run()
    assert not at.button[0].disabled
