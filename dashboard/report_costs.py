"""Reports part 2: spending per supplier, supplier price comparison, and expenses."""
import html

import pandas as pd
import streamlit as st

from dashboard import api, texts
from dashboard import texts_reports as tr
from dashboard.format import change_badge, money, money_ltr, pct_change
from dashboard.format import qty as fmt_qty

SHOW_LIMIT = 40


def _pct(value) -> str:
    """A percentage kept left-to-right so Arabic text does not flip the % sign."""
    return f"\u2066{value}%\u2069"


def _label(category: str) -> str:
    return texts.CATEGORY_AR.get(category, category)


def _section(title: str) -> None:
    st.markdown(f'<div class="section">{html.escape(title)}</div>', unsafe_allow_html=True)


def _hero(label: str, value: float, sub: str) -> None:
    st.markdown(f'<div class="hero"><div class="label">{label}</div>'
                f'<div class="value">{money(value)}</div><div class="sub">{sub}</div></div>',
                unsafe_allow_html=True)


def _line(title: str, small: str, amount: str, css: str = "amt") -> str:
    return (f'<div class="line"><div><b>{html.escape(title)}</b><br><small>{small}</small></div>'
            f'<div class="{css}">{amount}</div></div>')


# ---------- who we buy from ----------
def suppliers_view(date_from, date_to):
    try:
        data = api.get("/reports/suppliers", date_from=date_from.isoformat(),
                       date_to=date_to.isoformat())
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    rows = data["suppliers"]
    if not rows:
        st.info(tr.RP_NOTHING)
        return
    _hero(tr.SP_TOTAL, data["total_spent"], f'{tr.SP_COMPANIES}: {len(rows)}')
    for sup in rows:
        small = f'{sup["purchases_count"]} {tr.SP_PURCHASES} · {_pct(sup["share_of_total_pct"])} {tr.SP_SHARE}'
        st.markdown(_line(sup["name"], small, money(sup["spent"])), unsafe_allow_html=True)
        with st.expander(f'{sup["name"]} · {tr.PR_ITEMS}'):
            st.markdown("".join(
                _line(ln["name"],
                      f'{tr.RP_QTY} {fmt_qty(ln["quantity"])} · {tr.SP_AVG_PRICE} {money(ln["average_price"])}',
                      money(ln["spent"])) for ln in sup["lines"]), unsafe_allow_html=True)


# ---------- who is cheapest ----------
def prices_view(date_from, date_to):
    try:
        data = api.get("/reports/supplier-prices", date_from=date_from.isoformat(),
                       date_to=date_to.isoformat())
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    items = [i for i in data["items"] if i["comparable"]]
    skipped = len(data["items"]) - len(items)
    if not items:
        st.info(tr.PR_NONE)
        return
    _hero(tr.PR_SAVINGS, data["total_potential_savings"], tr.PR_SAVINGS_NOTE)

    _section(tr.PR_BEST_SUPPLIER)
    st.markdown("".join(
        _line(s["supplier_name"],
              f'{tr.PR_CHEAPEST_IN} {s["items_cheapest"]} {tr.PR_OF} {s["items_compared"]} {tr.PR_ITEMS}',
              _pct(s["cheapest_rate_pct"]))
        for s in data["supplier_scores"]), unsafe_allow_html=True)

    _section(tr.PR_COMPARE)
    for item in sorted(items, key=lambda i: i["potential_savings"], reverse=True):
        title = f'{item["product_name"]} · {tr.PR_SAVE} {money_ltr(item["potential_savings"])}'
        with st.expander(title):
            lines = []
            for s in item["suppliers"]:
                if s["is_cheapest"]:
                    extra, css = tr.PR_CHEAPEST, "amt"
                else:
                    extra, css = _pct('+' + str(s["price_vs_cheapest_pct"])), "amt out"
                small = f'{tr.PR_LAST} {money(s["last_price"])} · {tr.RP_QTY} {fmt_qty(s["quantity"])}'
                lines.append(_line(s["supplier_name"], small,
                                   f'{money(s["average_price"])}<br><small>{extra}</small>', css))
            st.markdown("".join(lines), unsafe_allow_html=True)
    if skipped:
        st.caption(f'{skipped} {tr.PR_SINGLE}')


# ---------- where the money goes ----------
def expenses_view(date_from, date_to):
    args = {"date_from": date_from.isoformat(), "date_to": date_to.isoformat()}
    try:
        data = api.get("/reports/expense-summary", **args)
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    cats = data["categories"]
    if not cats:
        st.info(tr.RP_NOTHING)
        return
    text, style = change_badge(pct_change(data["total"], data["previous_total"]), good_up=False)
    badge = f'<small class="chg {style}">{text}</small>' if text else ""
    _hero(tr.EX_TOTAL, data["total"], badge)

    key_rows = [c for c in cats if c["category"] in tr.KEY_CATEGORIES]
    if key_rows:
        _section(tr.EX_KEY)
        st.markdown("".join(
            _line(_label(c["category"]), f'{c["entries"]} {tr.EX_ENTRIES} · {_pct(c["share_pct"])}',
                  money(c["total"])) for c in key_rows), unsafe_allow_html=True)
    _section(tr.EX_ALL)
    st.markdown("".join(
        _line(_label(c["category"]), f'{c["entries"]} {tr.EX_ENTRIES} · {_pct(c["share_pct"])}',
              money(c["total"])) for c in cats), unsafe_allow_html=True)

    names = [c["category"] for c in cats]
    _section(tr.EX_PICK)
    chosen = st.selectbox(tr.EX_PICK, names, key="rp_cat", format_func=_label,
                          label_visibility="collapsed")
    try:
        detail = api.get("/reports/expense-detail", category=chosen, **args)
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    st.markdown(
        f'<div class="kvbox"><div class="kv"><span>{tr.EX_TOTAL}</span>'
        f'<span class="val">{money(detail["total"])}</span></div>'
        f'<div class="kv"><span>{tr.EX_AVERAGE}</span>'
        f'<span class="val">{money(detail["average_per_entry"])}</span></div></div>',
        unsafe_allow_html=True)
    months = detail["months"]
    if any(m["total"] for m in months):
        _section(tr.EX_MONTHLY)
        st.bar_chart(pd.DataFrame({"total": [m["total"] for m in months]},
                                  index=[m["month"] for m in months]),
                     color="#0F766E", height=200)
    _section(tr.EX_LIST)
    shown = detail["items"][:SHOW_LIMIT]
    st.markdown("".join(
        _line(it["description"] or _label(chosen), it["date"], money(it["amount"]))
        for it in shown), unsafe_allow_html=True)
    if len(detail["items"]) > SHOW_LIMIT:
        st.caption(tr.EX_MORE)
