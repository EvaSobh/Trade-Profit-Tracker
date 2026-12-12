"""Reports: profit for any period, best products and shops, and a whole year."""
import datetime
import html

import pandas as pd
import streamlit as st

from dashboard import api, periods, report_costs, texts
from dashboard import texts_reports as tr
from dashboard.format import change_badge, money, pct_change
from dashboard.format import qty as fmt_qty

VIEWS = [tr.RP_PROFIT, tr.RP_BEST, tr.RP_YEAR, tr.RP_SUPPLIERS, tr.RP_PRICES, tr.RP_EXPENSES]


# ---------- small HTML pieces ----------
def _badge(now, before, good_up=True) -> str:
    text, style = change_badge(pct_change(now, before), good_up)
    return f'<small class="chg {style}">{text}</small>' if text else ""


def _kv_rows(now: dict, before: dict) -> str:
    rows = [
        (tr.K_REVENUE, "revenue", True),
        (tr.K_COGS, "cost_of_goods_sold", False),
        (tr.K_GROSS, "gross_profit", True),
        (tr.K_EXPENSES, "expenses_total", False),
        (tr.K_PURCHASES, "purchases_total", None),
        (tr.K_RECEIVED, "money_received", True),
        (tr.K_OWED, "still_owed", None),
    ]
    html_rows = "".join(
        f'<div class="kv"><span>{label}</span><span class="val">{money(now[key])}'
        f'{_badge(now[key], before[key], good_up)}</span></div>'
        for label, key, good_up in rows
    )
    return f'<div class="kvbox">{html_rows}</div>'


def _hero(label: str, value: float, badge: str, sub: str) -> str:
    return (f'<div class="hero"><div class="label">{label}</div>'
            f'<div class="value">{money(value)}</div>'
            f'<div class="sub">{sub} {badge}</div></div>')


# ---------- period picker ----------
def _pick_period():
    today = datetime.date.today()
    key = st.selectbox(tr.RP_PERIOD, periods.PRESET_KEYS, key="rp_preset",
                       format_func=tr.PRESET_LABELS.get)
    if key != "custom":
        return periods.preset_range(key, today)
    left, right = st.columns(2)
    date_from = left.date_input(tr.RP_FROM, value=today.replace(day=1), max_value=today,
                                key="rp_from")
    date_to = right.date_input(tr.RP_TO, value=today, max_value=today, key="rp_to")
    if date_from > date_to:
        st.warning(tr.RP_BAD_RANGE)
        return None
    return date_from, date_to


# ---------- views ----------
def _profit_view(date_from, date_to):
    cmp_from, cmp_to = periods.comparison_range(date_from, date_to)
    try:
        now = api.get("/reports/summary", date_from=date_from.isoformat(),
                      date_to=date_to.isoformat())["current"]
        before = api.get("/reports/summary", date_from=cmp_from.isoformat(),
                         date_to=cmp_to.isoformat())["current"]
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    if not (now["revenue"] or now["expenses_total"] or now["purchases_total"]):
        st.info(tr.RP_NOTHING)
    sub = f'{tr.K_REVENUE}: {money(now["revenue"])}'
    st.markdown(_hero(tr.RP_NET, now["net_profit"],
                      _badge(now["net_profit"], before["net_profit"]), sub),
                unsafe_allow_html=True)
    st.markdown(_kv_rows(now, before), unsafe_allow_html=True)
    st.caption(f'{tr.RP_COMPARED}: {cmp_from} → {cmp_to}')


def _rank_rows(rows: list, sort_by: str) -> str:
    out = []
    for row in rows:
        main = (fmt_qty(row["units_sold"]) if sort_by == "units"
                else money(row["profit"] if sort_by == "profit" else row["revenue"]))
        margin = f' · {tr.RP_MARGIN} {row["margin_pct"]}%' if row["margin_pct"] is not None else ""
        details = (f'{tr.RP_QTY} {fmt_qty(row["units_sold"])} · '
                   f'{tr.K_REVENUE} {money(row["revenue"])}{margin}')
        out.append(
            f'<div class="line"><div><b>{row["rank"]}. {html.escape(row["name"])}</b><br>'
            f'<small>{details}</small></div><div class="amt">{main}</div></div>')
    return "".join(out)


def _best_view(date_from, date_to):
    sort_by = st.selectbox(tr.RP_SORT, list(tr.SORT_LABELS), key="rp_sort",
                           format_func=tr.SORT_LABELS.get)
    worst = st.checkbox(tr.RP_WORST, key="rp_worst")
    by_group = st.checkbox(tr.RP_BY_GROUP, key="rp_group")
    order = "worst" if worst else "best"
    args = {"date_from": date_from.isoformat(), "date_to": date_to.isoformat(),
            "order": order, "limit": 5}
    shop_sort = sort_by if sort_by != "units" else "profit"
    try:
        products = api.get("/reports/top-products", sort_by=sort_by,
                           level="group" if by_group else "item", **args)["rows"]
        shops = api.get("/reports/top-customers", sort_by=shop_sort, **args)["rows"]
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    st.markdown(f'<div class="section">{tr.RP_PRODUCTS}</div>', unsafe_allow_html=True)
    st.markdown(_rank_rows(products, sort_by) or tr.RP_NOTHING, unsafe_allow_html=True)
    st.markdown(f'<div class="section">{tr.RP_SHOPS}</div>', unsafe_allow_html=True)
    if sort_by == "units":
        st.caption(tr.RP_SHOPS_NOTE)
    st.markdown(_rank_rows(shops, shop_sort) or tr.RP_NOTHING, unsafe_allow_html=True)


def _year_view():
    this_year = datetime.date.today().year
    year = st.selectbox(tr.RP_YEAR_PICK, [this_year - i for i in range(4)], key="rp_year")
    try:
        data = api.get("/reports/yearly", year=year)
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    totals, before = data["totals"], data["previous_year"]
    st.markdown(_hero(tr.RP_NET, totals["net_profit"],
                      _badge(totals["net_profit"], before["net_profit"]),
                      f'{tr.K_REVENUE}: {money(totals["revenue"])}'),
                unsafe_allow_html=True)
    st.markdown(_kv_rows(totals, before), unsafe_allow_html=True)

    best, worst = data["best_month"], data["worst_month"]
    if best and worst:
        st.markdown(
            f'<div class="kvbox"><div class="kv"><span>{tr.RP_BEST_MONTH}</span>'
            f'<span class="val">{tr.MONTHS_AR[best["month"]]} · {money(best["net_profit"])}</span></div>'
            f'<div class="kv"><span>{tr.RP_WORST_MONTH}</span>'
            f'<span class="val">{tr.MONTHS_AR[worst["month"]]} · {money(worst["net_profit"])}</span>'
            f'</div></div>', unsafe_allow_html=True)

    months = data["months"]
    st.markdown(f'<div class="section">{tr.RP_MONTHLY_NET}</div>', unsafe_allow_html=True)
    st.bar_chart(pd.DataFrame({"net_profit": [m["net_profit"] for m in months]},
                              index=[m["month"] for m in months]), color="#0F766E", height=220)
    active = [m for m in months if m["revenue"] or m["expenses_total"] or m["purchases_total"]]
    st.markdown(f'<div class="section">{tr.RP_MONTHS_TABLE}</div>', unsafe_allow_html=True)
    for m in reversed(active):
        css = "amt out" if m["net_profit"] < 0 else "amt"
        st.markdown(
            f'<div class="line"><div><b>{tr.MONTHS_AR[m["month"]]}</b><br>'
            f'<small>{tr.K_REVENUE} {money(m["revenue"])} · {tr.K_EXPENSES} '
            f'{money(m["expenses_total"])}</small></div>'
            f'<div class="{css}">{money(m["net_profit"])}</div></div>', unsafe_allow_html=True)


def render():
    st.title(texts.REPORTS)
    # A radio with a key remembers the choice across reruns (st.tabs would forget it).
    view = st.radio("view", VIEWS, horizontal=True, key="rp_view", label_visibility="collapsed")
    if view == tr.RP_YEAR:
        _year_view()
    else:
        period = _pick_period()
        if period:
            show = {tr.RP_BEST: _best_view, tr.RP_SUPPLIERS: report_costs.suppliers_view,
                    tr.RP_PRICES: report_costs.prices_view,
                    tr.RP_EXPENSES: report_costs.expenses_view}.get(view, _profit_view)
            show(*period)
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()
