"""Reports page tests against a fake in-memory API."""
import datetime
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import api, periods, texts  # noqa: E402
from dashboard import texts_reports as tr  # noqa: E402


def summary(revenue, net):
    return {"revenue": revenue, "money_received": revenue / 2, "still_owed": revenue / 2,
            "cost_of_goods_sold": revenue * 0.6, "gross_profit": revenue * 0.4,
            "expenses_total": 50.0, "net_profit": net, "purchases_total": 70.0,
            "cash_flow": 0, "units_sold": 3, "sales_count": 2}


def rank_rows():
    return {"rows": [
        {"id": 1, "name": "Rice <b>5kg</b>", "units_sold": 10, "revenue": 150.0,
         "cost_of_goods_sold": 100.0, "profit": 50.0, "margin_pct": 33.3, "rank": 1},
        {"id": 2, "name": "Oil", "units_sold": 4, "revenue": 40.0,
         "cost_of_goods_sold": 40.0, "profit": 0.0, "margin_pct": 0.0, "rank": 2}]}


MONTHS = [{"month": m, "revenue": 0.0, "expenses_total": 0.0, "purchases_total": 0.0,
           "net_profit": 0.0} for m in range(1, 13)]
MONTHS[9].update(revenue=1000.0, expenses_total=300.0, net_profit=200.0, purchases_total=500.0)
MONTHS[10].update(revenue=800.0, expenses_total=400.0, net_profit=-50.0, purchases_total=300.0)


@pytest.fixture
def fake_api(monkeypatch):
    calls = []

    def get(path, **params):
        calls.append((path, params))
        if path == "/reports/summary":
            # the actual period has more money than the comparison period
            return {"current": summary(200.0, 100.0)} if params["date_from"] == \
                periods.preset_range("this_month", datetime.date.today())[0].isoformat() \
                else {"current": summary(100.0, 50.0)}
        if path in ("/reports/top-products", "/reports/top-customers"):
            return rank_rows()
        if path == "/reports/yearly":
            return {"year": params["year"], "totals": summary(1800.0, 150.0),
                    "previous_year": summary(900.0, 300.0), "months": MONTHS,
                    "best_month": {"month": 10, "net_profit": 200.0},
                    "worst_month": {"month": 11, "net_profit": -50.0}}
        raise KeyError(path)

    monkeypatch.setattr(api, "get", get)
    monkeypatch.setattr(st, "page_link", lambda *a, **k: None)
    return calls


def open_page(view=None):
    at = AppTest.from_file(os.path.join(ROOT, "dashboard", "views", "reports.py"),
                           default_timeout=20).run()
    if view:
        at.radio(key="rp_view").set_value(view).run()
    return at


def md(at):
    return " ".join(m.value for m in at.markdown)


def test_profit_view_shows_figures_and_a_fair_comparison(fake_api):
    at = open_page()
    assert not at.exception
    text = md(at)
    assert "$100.00" in text and "$200.00" in text            # net profit and revenue
    assert "+100.0%" in text                                  # net profit doubled
    assert "chg good" in text and "chg bad" in text           # expenses flat? revenue up = good
    calls = [c for c in fake_api if c[0] == "/reports/summary"]
    assert len(calls) == 2                                    # period and its comparison
    today = datetime.date.today()
    cmp_from, cmp_to = periods.comparison_range(today.replace(day=1), today)
    assert calls[1][1] == {"date_from": cmp_from.isoformat(), "date_to": cmp_to.isoformat()}


def test_custom_period_with_bad_dates_warns(fake_api):
    at = open_page()
    at.selectbox(key="rp_preset").set_value("custom").run()
    at.date_input(key="rp_from").set_value(datetime.date.today()).run()
    at.date_input(key="rp_to").set_value(datetime.date.today() - datetime.timedelta(days=3)).run()
    assert any(tr.RP_BAD_RANGE in w.value for w in at.warning)


def test_best_view_lists_products_and_shops_safely(fake_api):
    at = open_page(tr.RP_BEST)
    assert not at.exception
    text = md(at)
    assert "Rice &lt;b&gt;5kg&lt;/b&gt;" in text              # names are escaped
    assert "$50.00" in text and tr.RP_PRODUCTS in text and tr.RP_SHOPS in text
    top = [c for c in fake_api if c[0] == "/reports/top-products"][-1][1]
    assert top["sort_by"] == "profit" and top["order"] == "best" and top["level"] == "item"


def test_worst_group_and_units_options_reach_the_api(fake_api):
    at = open_page(tr.RP_BEST)
    at.selectbox(key="rp_sort").set_value("units").run()
    at.checkbox(key="rp_worst").check().run()
    at.checkbox(key="rp_group").check().run()
    top = [c for c in fake_api if c[0] == "/reports/top-products"][-1][1]
    shop = [c for c in fake_api if c[0] == "/reports/top-customers"][-1][1]
    assert top["sort_by"] == "units" and top["order"] == "worst" and top["level"] == "group"
    assert shop["sort_by"] == "profit"                         # shops can't sort by units
    assert any(tr.RP_SHOPS_NOTE in c.value for c in at.caption)


def test_year_view_shows_totals_best_month_and_a_chart(fake_api):
    at = open_page(tr.RP_YEAR)
    assert not at.exception
    text = md(at)
    assert "$150.00" in text and "$1,800.00" in text
    assert tr.MONTHS_AR[10] in text and tr.MONTHS_AR[11] in text   # active months
    assert tr.MONTHS_AR[3] not in text                                # empty months hidden
    assert "amt out" in text                                             # the losing month
    # the chart element is named differently across Streamlit versions, so look for "chart"
    assert any("chart" in str(getattr(el, "type", "")) for el in at.main)
