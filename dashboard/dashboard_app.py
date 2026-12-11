"""Entry point. Run from the project root:
    streamlit run dashboard/dashboard_app.py
"""
import os
import sys

# Make `app` and `dashboard` importable no matter where Streamlit starts from.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from app import config
from dashboard import style, texts

st.set_page_config(page_title=texts.APP_TITLE, page_icon="🧾", layout="centered")
style.apply()

# Warn loudly when we're looking at fake data.
if not config.IS_REAL_DATABASE:
    st.markdown(f'<div class="demo-banner">{texts.DEMO_BANNER}</div>', unsafe_allow_html=True)

pages = [
    st.Page("views/home.py", title=texts.HOME, default=True),
    st.Page("views/sale.py", title=texts.SALE),
    st.Page("views/purchase.py", title=texts.PURCHASE),
    st.Page("views/expense.py", title=texts.EXPENSE),
    st.Page("views/debts.py", title=texts.DEBTS),
    st.Page("views/stock.py", title=texts.STOCK),
    st.Page("views/reports.py", title=texts.REPORTS),
    st.Page("views/reminders.py", title=texts.REMINDERS),
]
# "hidden": we draw our own big buttons instead of Streamlit's side menu.
st.navigation(pages, position="hidden").run()
