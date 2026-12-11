"""Home page: this month at a glance, big tiles, what needs attention."""
import datetime

import streamlit as st

from dashboard import api, texts
from dashboard.format import change_text, days_text, money

MONTHS = ["", "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
          "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def _attention(need: dict, debts: dict):
    items = []  # (text, is_red)
    if need["overdue_reminders"]:
        items.append((f"🔔 تذكيرات متأخرة: {need['overdue_reminders']}", True))
    if need["broken_promises"]:
        items.append((f"💸 محلات لم تلتزم بوعد الدفع: {need['broken_promises']}", True))
    if need["out_of_stock"]:
        items.append((f"📦 أصناف نفدت: {need['out_of_stock']}", True))
    if need["reminders_today"]:
        items.append((f"📅 تذكيرات اليوم: {need['reminders_today']}", False))
    if need["low_stock"]:
        items.append((f"📉 أصناف أوشكت على النفاد: {need['low_stock']}", False))
    if need["shops_owing"]:
        oldest = days_text(debts["oldest_debt_days"])
        items.append((f"🏪 {need['shops_owing']} محلات عليها دين، أقدمه منذ {oldest}", False))

    st.markdown(f'<div class="section">{texts.ATTENTION}</div>', unsafe_allow_html=True)
    if not items:
        st.markdown(f'<div class="ok">{texts.ALL_GOOD}</div>', unsafe_allow_html=True)
    for text, red in items:
        css = "item red" if red else "item"
        st.markdown(f'<div class="{css}">{text}</div>', unsafe_allow_html=True)


def render():
    try:
        data = api.get("/home")
        settings = api.get("/settings")
    except Exception:
        st.error(texts.ERR_SERVER)
        return

    today = datetime.date.fromisoformat(data["as_of"])
    st.markdown(
        f'<div class="top"><span class="name">{texts.APP_TITLE}</span>'
        f'<span class="date">{today.day} {MONTHS[today.month]} {today.year}</span></div>',
        unsafe_allow_html=True,
    )

    now = data["this_month"]
    # Same number of days last month, so the comparison is fair (falls back to the whole month).
    before = data.get("last_month_to_date") or data["last_month"]
    change = change_text(now["net_profit"], before["net_profit"])
    change_part = f" · مقارنة بنفس الفترة من الشهر الماضي <b>{change}</b>" if change else ""
    st.markdown(
        f'<div class="hero"><div class="label">{texts.NET_PROFIT}</div>'
        f'<div class="value">{money(now["net_profit"])}</div>'
        f'<div class="sub">{texts.SALES_LABEL}: <b>{money(now["revenue"])}</b>{change_part}</div></div>',
        unsafe_allow_html=True,
    )

    # Big tiles: what the father does every day.
    a, b = st.columns(2)
    with a:
        st.page_link("views/sale.py", label=f"🛒  {texts.SALE}")
        st.page_link("views/expense.py", label=f"⛽  {texts.EXPENSE}")
        st.page_link("views/stock.py", label=f"📦  {texts.STOCK}")
    with b:
        st.page_link("views/purchase.py", label=f"🚚  {texts.PURCHASE}")
        st.page_link("views/debts.py", label=f"💰  {texts.DEBTS}")
        st.page_link("views/reports.py", label=f"📊  {texts.REPORTS}")

    _attention(data["needs_attention"], data["debts"])
    st.page_link("views/reminders.py", label=texts.REM_ALL)

    st.markdown(
        f'<div class="section">{texts.OWED}</div>'
        f'<div class="card"><span>{data["debts"]["shops_owing"]} محلات</span>'
        f'<span class="v">{money(data["debts"]["total_owed"])}</span></div>',
        unsafe_allow_html=True,
    )

    st.markdown(f'<div class="footer">database: {settings["database"]}</div>', unsafe_allow_html=True)


render()
