"""Stock page tests against a fake in-memory API."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import api, texts  # noqa: E402

PRODUCTS = [
    {"id": 1, "name": "Rice", "display_name": "Food - Rice", "unit": "bag", "archived": False},
    {"id": 2, "name": "Oil", "display_name": "Food - Oil", "unit": "box", "archived": False},
    {"id": 3, "name": "Soap", "display_name": "Cleaning - Soap", "unit": "box", "archived": False},
]
STOCK_ROWS = [
    {"product_id": 1, "product_name": "Food - Rice", "group_id": 1, "in_stock": 14.0},
    {"product_id": 2, "product_name": "Food - Oil", "group_id": 1, "in_stock": 0.0},
    {"product_id": 3, "product_name": "Cleaning - Soap", "group_id": 2, "in_stock": 40.0},
]
GROUPS_STOCK = [
    {"group_id": 2, "group_name": "Cleaning", "items": [STOCK_ROWS[2]]},
    {"group_id": 1, "group_name": "Food", "items": [STOCK_ROWS[0], STOCK_ROWS[1]]},
]
LOW = [{"product_id": 1, "status": "low", "days_left": 3.2},
       {"product_id": 2, "status": "out", "days_left": 0.0}]


@pytest.fixture
def fake_api(monkeypatch):
    posts = []
    data = {
        "/stock/groups": GROUPS_STOCK, "/stock": STOCK_ROWS, "/products": PRODUCTS,
        "/product-groups": [{"id": 1, "name": "Food"}, {"id": 2, "name": "Cleaning"}],
        "/home": {"low_stock": LOW},
    }
    monkeypatch.setattr(api, "get", lambda path, **p: data[path])
    monkeypatch.setattr(api, "post", lambda path, body: posts.append((path, body)) or {})
    monkeypatch.setattr(st, "page_link", lambda *a, **k: None)
    st.cache_data.clear()
    return posts


def open_page(view=None):
    at = AppTest.from_file(os.path.join(ROOT, "dashboard", "views", "stock.py"),
                           default_timeout=20).run()
    if view:
        at.radio(key="stock_view").set_value(view).run()
    return at


def md(at):
    return " ".join(m.value for m in at.markdown)


def test_stock_lists_items_with_units_and_warnings(fake_api):
    at = open_page()
    assert not at.exception
    text = md(at)
    assert "14 bag" in text and "40 box" in text
    assert texts.ST_OUT in text and texts.ST_LOW_FOR not in text   # no "enough for N days" note
    assert 'class="amt out"' in text and 'class="amt low"' in text
    assert texts.ST_OUT_COUNT in text and texts.ST_LOW_COUNT in text
    labels = [e.label for e in at.expander]
    assert any("Food" in l and "⚠️" in l for l in labels)       # group with problems flagged
    assert not any("⚠️" in l for l in labels if "Cleaning" in l)


def test_search_filters_items(fake_api):
    at = open_page()
    at.text_input(key="stock_q").set_value("soap").run()
    text = md(at)
    assert "Cleaning - Soap" in text and "Food - Rice" not in text
    at.text_input(key="stock_q").set_value("zzz").run()
    assert any(texts.ST_NO_MATCH in i.value for i in at.info)


def test_new_group_saves_once_and_stays_on_the_view(fake_api):
    at = open_page(texts.ST_NEW_GROUP)
    assert at.button[-1].disabled
    at.text_input(key="gr_n_0").set_value("Drinks").run()
    at.button[-1].click().run()
    assert fake_api == [("/product-groups", {"name": "Drinks"})]
    assert at.radio(key="stock_view").value == texts.ST_NEW_GROUP
    assert at.button[-1].disabled                                 # fresh empty form


def test_new_item_with_existing_unit_and_group(fake_api):
    at = open_page(texts.ST_NEW_ITEM)
    at.text_input(key="it_n_0").set_value("Sugar").run()
    at.selectbox(key="it_g_0").set_value(1).run()
    at.button[-1].click().run()
    assert fake_api == [("/products", {"name": "Sugar", "unit": "bag", "group_id": 1})]


def test_new_item_with_a_new_unit_needs_its_name(fake_api):
    at = open_page(texts.ST_NEW_ITEM)
    at.text_input(key="it_n_0").set_value("Eggs").run()
    at.selectbox(key="it_u_0").set_value("__new__").run()
    assert at.button[-1].disabled                                 # unit name still empty
    at.text_input(key="it_un_0").set_value("tray").run()
    at.button[-1].click().run()
    assert fake_api[0][1]["unit"] == "tray" and fake_api[0][1]["group_id"] is None


def test_hide_item_warns_when_stock_remains_and_posts_archive(fake_api):
    at = open_page(texts.ST_HIDE_ITEM)
    assert not at.exception
    assert any(texts.HIDE_STILL in w.value for w in at.warning)   # Rice still has 14 bags
    at.button[-1].click().run()
    assert fake_api == [("/products/1/archive", {})]
