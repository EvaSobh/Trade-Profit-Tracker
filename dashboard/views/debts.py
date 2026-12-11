"""Shop debts: who owes what and for how long, a shop's statement, and recording payments."""
import datetime
import html

import streamlit as st

from dashboard import api, forms, texts
from dashboard.format import age_level, days_text, money, money_ltr
from dashboard.promises import is_broken, progress_text

NAME = "payment"


@st.cache_data(ttl=20)
def _load():
    promises = {}
    for p in api.get("/home")["payment_promises"]:  # open promises, soonest first
        promises.setdefault(p["customer_id"], []).append(p)
    return api.get("/customers/debts"), api.get("/customers"), promises


def _promise_line(promise: dict) -> str:
    amount = f'{texts.PROMISED} {money_ltr(promise["promised_amount"])}' \
        if promise["promised_amount"] else texts.PROMISED_ANY
    css = "promise late" if is_broken(promise) else "promise"
    return (f'<div class="{css}">{amount} {texts.PROMISED_ON} '
            f'<span dir="ltr">{promise["due_date"]}</span> · {progress_text(promise)}</div>')


def _debt_card(row: dict, promises=()) -> str:
    level = age_level(row["days_outstanding"])
    css = "debt" if level == "ok" else f"debt {level}"
    notes = "".join(_promise_line(p) for p in promises)
    return (
        f'<div class="{css}"><div><div class="nm">{html.escape(row["customer_name"])}</div>'
        f'<div class="meta">{texts.SINCE} {days_text(row["days_outstanding"])}</div>{notes}</div>'
        f'<div class="amt">{money(row["balance"])}</div></div>'
    )


def _statement_line(line: dict) -> str:
    debit, credit = line["debit"], line["credit"]
    change = (f'<span class="plus">+{money(debit)}</span>' if debit
              else f'<span class="minus">-{money(credit)}</span>')
    return (
        f'<div class="line"><div><b>{html.escape(line["description"])}</b><br>'
        f'<small>{line["date"]}</small></div>'
        f'<div class="amt">{change}<br><small>{texts.BALANCE} {money_ltr(line["balance"])}</small></div></div>'
    )


def _debts_tab(debts: dict, customers: list, promises: dict):
    rows = debts["customers"]
    st.markdown(
        f'<div class="card"><span>{texts.OWED}</span>'
        f'<span class="v">{money(debts["total_owed"])}</span></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    if not rows:
        st.markdown(f'<div class="ok">{texts.NO_DEBTS}</div>', unsafe_allow_html=True)
    for row in rows:
        st.markdown(_debt_card(row, promises.get(row["customer_id"], ())),
                    unsafe_allow_html=True)

    if not customers:
        return
    st.markdown(f'<div class="section">{texts.STATEMENT}</div>', unsafe_allow_html=True)
    names = {c["id"]: c["name"] for c in customers}
    first = rows[0]["customer_id"] if rows else customers[0]["id"]
    ids = list(names)
    chosen = st.selectbox(texts.SHOP, ids, index=ids.index(first), format_func=names.get,
                          key="debt_stmt")
    try:
        statement = api.get(f"/customers/{chosen}/statement")
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    lines = statement["lines"]
    if not lines:
        st.caption(texts.NO_LINES)
        return
    for line in reversed(lines[-15:]):  # newest first, last 15 movements
        st.markdown(_statement_line(line), unsafe_allow_html=True)


def _fill(key: str, value: float):
    st.session_state[key] = value


def _payment_tab(debts: dict, customers: list):
    if not customers:
        st.warning(texts.NO_SHOPS)
        return
    n = forms.form_number(NAME)
    names = {c["id"]: c["name"] for c in customers}
    owed = {r["customer_id"]: r["balance"] for r in debts["customers"]}

    customer_id = st.selectbox(texts.SHOP, list(names), format_func=names.get, key=f"pay_c_{n}")
    due = float(owed.get(customer_id, 0.0))
    st.caption(f"{texts.OWES_NOW}: {money_ltr(due)}" if due else texts.OWES_NOTHING)

    # The amount always starts empty (a pre-filled form could be saved twice by accident).
    # The full-debt button fills it in on purpose.
    amount_key = f"pay_a_{n}"  # no shop in the name: changing the shop keeps what was typed
    amount = st.number_input(texts.PAY_AMOUNT, min_value=0.0, value=0.0, step=5.0, format="%.2f",
                             key=amount_key)
    if due:
        st.button(f"{texts.PAY_FULL} ({money_ltr(due)})", key=f"pay_full_{n}_{customer_id}",
                  on_click=_fill, args=(amount_key, due), use_container_width=True)
    note = st.text_input(texts.NOTE, key=f"pay_n_{n}")
    today = datetime.date.today()
    date = st.date_input(texts.DATE, value=today, max_value=today, key=f"pay_d_{n}")

    problem = texts.NEED_AMOUNT if amount <= 0 else None
    if problem:
        st.warning(problem)
    elif amount > due + 0.005:
        st.info(texts.OVERPAY)

    forms.submit(
        texts.SAVE_PAYMENT, name=NAME, problem=problem, path="/payments",
        body={"date": date.isoformat(), "customer_id": customer_id,
              "amount": amount, "note": note.strip()},
        message=f"{texts.PAYMENT_SAVED} {names[customer_id]} · {money(amount)}",
    )


def render():
    st.title(texts.DEBTS)
    forms.flash(NAME)
    try:
        debts, customers, promises = _load()
    except Exception:
        st.error(texts.ERR_SERVER)
        return

    # A radio with a key remembers the choice. (st.tabs forgets it whenever the elements
    # above it change, like the "saved" message appearing and disappearing.)
    view = st.radio("view", [texts.TAB_DEBTS, texts.TAB_PAY], horizontal=True,
                    key="debts_view", label_visibility="collapsed")
    if view == texts.TAB_PAY:
        _payment_tab(debts, customers)
    else:
        _debts_tab(debts, customers, promises)
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()
