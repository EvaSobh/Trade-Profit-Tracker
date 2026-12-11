"""Reminders page tests against a fake in-memory API."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import api, texts  # noqa: E402


def reminder(id, text, days, kind="note", customer=None, amount=None):
    return {"id": id, "text": text, "days_until": days, "due_date": "2026-12-20",
            "kind": kind, "amount": amount, "done": False,
            "customer": {"id": customer, "name": "Green Shop"} if customer else None}


AGENDA = {
    "overdue": [reminder(1, "Call Elviv <b>now</b>", -3)],
    "today": [reminder(2, "Collect from Green Shop", 0, "payment", 1, 200.0)],
    "tomorrow": [], "next_7_days": [], "later": [reminder(3, "Renew licence", 40)],
    "counts": {},
}
PROMISES = [{"reminder_id": 2, "progress": "partly", "paid_since": 50.0,
             "promised_amount": 200.0}]
CUSTOMERS = [{"id": 1, "name": "Green Shop"}, {"id": 2, "name": "Corner Store"}]


@pytest.fixture
def fake_api(monkeypatch):
    posts = []
    data = {"/reminders/agenda": AGENDA, "/home": {"payment_promises": PROMISES},
            "/customers": CUSTOMERS}
    monkeypatch.setattr(api, "get", lambda path, **p: data[path])
    monkeypatch.setattr(api, "post", lambda path, body: posts.append((path, body)) or {})
    monkeypatch.setattr(st, "page_link", lambda *a, **k: None)
    return posts


def open_page(view=None):
    at = AppTest.from_file(os.path.join(ROOT, "dashboard", "views", "reminders.py"),
                           default_timeout=20).run()
    if view:
        at.radio(key="rem_view").set_value(view).run()
    return at


def md(at):
    return " ".join(m.value for m in at.markdown)


def test_groups_and_cards(fake_api):
    at = open_page()
    assert not at.exception
    text = md(at)
    assert texts.G_OVERDUE in text and texts.G_TODAY in text and texts.G_LATER in text
    assert "item red" in text                                  # overdue is red
    assert "Call Elviv &lt;b&gt;now&lt;/b&gt;" in text         # no HTML injection
    assert texts.P_PARTLY in text and "$200.00" in text        # promise progress


def test_done_button_marks_done_and_shows_message(fake_api):
    at = open_page()
    at.button(key="rem_done_2").click().run()
    assert fake_api == [("/reminders/2/done", {})]
    assert any(texts.REM_DONE_MSG in s.value for s in at.success)


def test_new_note_needs_text_then_saves(fake_api):
    at = open_page(texts.REM_NEW)
    assert at.button[-1].disabled
    at.text_input(key="rem_t_0").set_value("Call the bank").run()
    at.button[-1].click().run()
    path, body = fake_api[0]
    assert path == "/reminders"
    assert body["kind"] == "note" and body["text"] == "Call the bank"
    assert body["customer_id"] is None and body["amount"] is None
    assert at.radio(key="rem_view").value == texts.REM_NEW     # stays on the form view


def test_payment_promise_with_automatic_text(fake_api):
    at = open_page(texts.REM_NEW)
    at.checkbox(key="rem_p_0").check().run()
    at.selectbox(key="rem_c_0").set_value(2).run()
    at.number_input(key="rem_a_0").set_value(120.0).run()
    assert not at.button[-1].disabled                          # text is automatic
    at.button[-1].click().run()
    _, body = fake_api[0]
    assert body["kind"] == "payment" and body["customer_id"] == 2
    assert body["amount"] == 120.0 and "Corner Store" in body["text"]
