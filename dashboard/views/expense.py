import datetime

import streamlit as st

from dashboard import api, forms, texts
from dashboard.format import money

NAME = "expense"


@st.cache_data(ttl=60)
def _categories():
    rows = api.get("/expenses/categories")
    names = []
    for row in rows:
        names.append(row if isinstance(row, str) else row.get("category") or row.get("name"))
    return [n for n in names if n]


def _label(name: str) -> str:
    return texts.CATEGORY_AR.get(name, name)


def render():
    st.title(texts.EXPENSE)
    forms.flash(NAME)

    try:
        categories = _categories()
    except Exception:
        st.error(texts.ERR_SERVER)
        return

    n = forms.form_number(NAME)
    NEW = "__new__"
    choice = st.selectbox(texts.CATEGORY, categories + [NEW],
                          format_func=lambda c: texts.NEW_CATEGORY if c == NEW else _label(c),
                          key=f"exp_c_{n}")
    category = choice
    if choice == NEW:
        category = st.text_input(texts.NEW_CATEGORY_NAME, key=f"exp_new_{n}").strip()

    amount = st.number_input(texts.AMOUNT, min_value=0.0, value=0.0, step=1.0, format="%.2f",
                             key=f"exp_a_{n}")
    note = st.text_input(texts.NOTE, key=f"exp_n_{n}")
    today = datetime.date.today()
    date = st.date_input(texts.DATE, value=today, max_value=today, key=f"exp_d_{n}")

    problem = None
    if not category:
        problem = texts.NEED_CATEGORY
    elif amount <= 0:
        problem = texts.NEED_AMOUNT
    if problem:
        st.warning(problem)

    forms.submit(
        texts.SAVE_EXPENSE, name=NAME, problem=problem, path="/expenses",
        body={"date": date.isoformat(), "category": category,
              "description": note.strip(), "amount": amount},
        message=f"{texts.EXPENSE_SAVED} {_label(category) if category else ''} · {money(amount)}",
    )
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()