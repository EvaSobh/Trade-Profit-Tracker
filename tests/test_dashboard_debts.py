"""Debts page tests against a fake in-memory API."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import api, texts  # noqa: E402

DEBTS = {
    "total_owed": 120.0,
    "customers": [
        {"customer_id": 1, "customer_name": "Green Shop", "balance": 100.0,
         "days_outstanding": 88, "age_buckets": {}},
        {"customer_id": 2, "customer_name": "Corner <b>Store</b>", "balance": 20.0,
         "days_outstanding": 5, "age_buckets": {}},
    ],
}
CUSTOMERS = [{"id": 1, "name": "Green Shop"}, {"id": 2, "name": "Corner <b>Store</b>"},
             {"id": 3, "name": "Clean Shop"}]
STATEMENT = {
    "customer_name": "Green Shop", "closing_balance": 100.0,
    "lines": [
        {"date": "2026-09-10", "type": "sale", "description": "Rice x 10 @ 15.00",
         "debit": 150.0, "credit": 0.0, "balance": 150.0},
        {"date": "2026-10-01", "type": "payment", "description": "Payment",
         "debit": 0.0, "credit": 50.0, "balance": 100.0},
    ],
}


PROMISES = [
    {"reminder_id": 7, "customer_id": 1, "promised_amount": 200.0, "due_date": "2026-12-10",
     "days_until": -2, "progress": "waiting", "paid_since": 0.0},       # broken
    {"reminder_id": 8, "customer_id": 2, "promised_amount": None, "due_date": "2026-12-30",
     "days_until": 18, "progress": "waiting", "paid_since": 0.0},       # still coming
]


@pytest.fixture
def fake_api(monkeypatch):
    posts = []
    data = {"/customers/debts": DEBTS, "/customers": CUSTOMERS,
            "/home": {"payment_promises": PROMISES}}

    def get(path, **params):
        if path.startswith("/customers/") and path.endswith("/statement"):
            return STATEMENT if path == "/customers/1/statement" else {"lines": []}
        return data[path]

    monkeypatch.setattr(api, "get", get)
    monkeypatch.setattr(api, "post", lambda path, body: posts.append((path, body)) or {})
    monkeypatch.setattr(st, "page_link", lambda *a, **k: None)
    st.cache_data.clear()
    return posts


def open_page(view=None):
    at = AppTest.from_file(os.path.join(ROOT, "dashboard", "views", "debts.py"),
                           default_timeout=20).run()
    if view:
        at.radio(key="debts_view").set_value(view).run()
    return at


def markdown_text(at):
    return " ".join(m.value for m in at.markdown)


def test_lists_debts_with_total_and_age_colors(fake_api):
    at = open_page()
    assert not at.exception
    text = markdown_text(at)
    assert "$120.00" in text and "$100.00" in text
    assert "debt late" in text          # 88 days is late
    assert "Corner &lt;b&gt;Store&lt;/b&gt;" in text   # shop names can't inject HTML


def test_statement_shows_movements(fake_api):
    at = open_page()
    text = markdown_text(at)
    assert "Rice x 10 @ 15.00" in text and "-$50.00" in text and "+$150.00" in text


def test_payment_starts_empty_full_button_fills_and_saves_once(fake_api):
    at = open_page(texts.TAB_PAY)
    assert at.number_input(key="pay_a_0").value == 0.0         # never pre-filled
    assert at.button[-1].disabled                                 # so Save is locked
    at.button(key="pay_full_0_1").click().run()                   # "pay the full debt"
    assert at.number_input(key="pay_a_0").value == 100.0
    at.number_input(key="pay_a_0").set_value(40.0).run()        # or any partial amount
    at.button[-1].click().run()
    assert fake_api == [("/payments", {"date": fake_api[0][1]["date"], "customer_id": 1,
                                       "amount": 40.0, "note": ""})]
    assert at.success                                             # saved message
    assert at.number_input(key="pay_a_1").value == 0.0          # fresh, empty form
    assert at.button[-1].disabled                                 # a stray tap does nothing
    try:
        at.button[-1].click().run()
    except Exception:
        pass
    assert len(fake_api) == 1                                     # never sent twice


def test_payment_needs_an_amount(fake_api):
    at = open_page(texts.TAB_PAY)
    at.selectbox(key="pay_c_0").set_value(3).run()                # shop with no debt
    assert at.number_input(key="pay_a_0").value == 0.0
    assert at.button[-1].disabled


def test_overpayment_is_allowed_with_a_note(fake_api):
    at = open_page(texts.TAB_PAY)
    at.number_input(key="pay_a_0").set_value(150.0).run()
    assert not at.button[-1].disabled
    assert any("الزيادة" in i.value for i in at.info)


def test_stays_on_the_payment_view_while_filling_the_form(fake_api):
    at = open_page(texts.TAB_PAY)
    at.selectbox(key="pay_c_0").set_value(2).run()                # pick another shop
    assert at.radio(key="debts_view").value == texts.TAB_PAY      # did not jump back
    at.number_input(key="pay_a_0").set_value(5.0).run()         # type an amount
    assert at.radio(key="debts_view").value == texts.TAB_PAY
    at.button[-1].click().run()                                   # save
    assert at.radio(key="debts_view").value == texts.TAB_PAY      # still on payments
    assert at.success                                             # and the message shows
    at.number_input(key="pay_a_1").set_value(7.0).run()         # keep working
    assert at.radio(key="debts_view").value == texts.TAB_PAY


def test_amount_survives_changing_the_shop(fake_api):
    at = open_page(texts.TAB_PAY)
    at.number_input(key="pay_a_0").set_value(25.0).run()
    at.selectbox(key="pay_c_0").set_value(2).run()                # he picked the wrong shop
    assert at.number_input(key="pay_a_0").value == 25.0           # the amount is still there
    assert at.radio(key="debts_view").value == texts.TAB_PAY


def test_debt_cards_show_promises_and_mark_broken_ones(fake_api):
    at = open_page()
    text = markdown_text(at)
    assert texts.PROMISED in text and "$200.00" in text and "2026-12-10" in text
    assert "promise late" in text                       # Green Shop's date has passed
    assert text.count('class="promise"') == 1            # Corner Store's is still ahead
    assert texts.PROMISED_ANY in text                    # a promise without an amount
