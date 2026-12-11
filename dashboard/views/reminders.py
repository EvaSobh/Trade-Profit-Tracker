"""Reminders: see what is due, mark it done, add a note or a shop's promise to pay."""
import datetime
import html

import streamlit as st

from dashboard import api, forms, texts
from dashboard.format import days_text, money_ltr
from dashboard.promises import progress_text

NAME = "reminder"
GROUPS = [
    ("overdue", texts.G_OVERDUE, "red"),
    ("today", texts.G_TODAY, "warn"),
    ("tomorrow", texts.G_TOMORROW, "warn"),
    ("next_7_days", texts.G_WEEK, "calm"),
    ("later", texts.G_LATER, "calm"),
]


def _when(reminder: dict) -> str:
    days = reminder["days_until"]
    if days < 0:
        return f"{texts.LATE_BY} {days_text(-days)}"
    if days == 0:
        return texts.G_TODAY
    if days == 1:
        return texts.TOMORROW
    return f"{texts.IN_DAYS} {days_text(days)}"


def _card(reminder: dict, level: str, promise) -> str:
    details = [_when(reminder), f'<span dir="ltr">{reminder["due_date"]}</span>']
    if reminder["customer"]:
        details.append(html.escape(reminder["customer"]["name"]))
    if reminder["amount"]:
        details.append(money_ltr(reminder["amount"]))
    if promise:
        details.append(progress_text(promise))
    css = f"item {level}".strip()
    return (f'<div class="{css}"><b>{html.escape(reminder["text"])}</b><br>'
            f'<small>{" · ".join(details)}</small></div>')


def _done(reminder_id: int, text: str):
    """Button callback: mark done, then leave a message for the next run to show."""
    try:
        api.post(f"/reminders/{reminder_id}/done", {})
    except Exception:
        st.session_state[f"{NAME}_err"] = texts.ERR_SERVER
        return
    st.session_state[f"{NAME}_msg"] = f"{texts.REM_DONE_MSG} {text}"


def _list_view():
    try:
        agenda = api.get("/reminders/agenda")
        promises = {p["reminder_id"]: p for p in api.get("/home")["payment_promises"]}
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    if not any(agenda[key] for key, _, _ in GROUPS):
        st.markdown(f'<div class="ok">{texts.REM_EMPTY}</div>', unsafe_allow_html=True)
    for key, title, level in GROUPS:
        items = agenda[key]
        if not items:
            continue
        st.markdown(f'<div class="section">{title} ({len(items)})</div>', unsafe_allow_html=True)
        for reminder in items:
            st.markdown(_card(reminder, level, promises.get(reminder["id"])),
                        unsafe_allow_html=True)
            st.button(texts.REM_DONE_BTN, key=f"rem_done_{reminder['id']}",
                      on_click=_done, args=(reminder["id"], reminder["text"]))


def _new_view():
    try:
        customers = api.get("/customers")
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    n = forms.form_number(NAME)
    today = datetime.date.today()

    text = st.text_input(texts.REM_TEXT, key=f"rem_t_{n}").strip()
    date = st.date_input(texts.REM_DATE, value=today + datetime.timedelta(days=1),
                         min_value=today, key=f"rem_d_{n}")
    promise = st.checkbox(texts.REM_PROMISE, key=f"rem_p_{n}") and bool(customers)

    customer_id, amount = None, 0.0
    names = {c["id"]: c["name"] for c in customers}
    if promise:
        customer_id = st.selectbox(texts.SHOP, list(names), format_func=names.get,
                                   key=f"rem_c_{n}")
        amount = st.number_input(texts.REM_AMOUNT, min_value=0.0, value=0.0, step=5.0,
                                 format="%.2f", key=f"rem_a_{n}")

    # A promise can use an automatic text; a plain note needs words.
    final_text = text or (f"دفعة من {names[customer_id]}" if promise else "")
    problem = None if final_text else texts.REM_NEED_TEXT
    if problem:
        st.warning(problem)

    forms.submit(
        texts.REM_SAVE, name=NAME, problem=problem, path="/reminders",
        body={"due_date": date.isoformat(), "text": final_text,
              "kind": "payment" if promise else "note",
              "customer_id": customer_id, "amount": amount or None},
        message=f"{texts.REM_SAVED} {final_text} · {date.isoformat()}",
    )


def render():
    st.title(texts.REMINDERS)
    err = st.session_state.pop(f"{NAME}_err", None)
    if err:
        st.error(err)
    forms.flash(NAME)

    # A radio with a key remembers the choice across reruns (st.tabs would forget it).
    view = st.radio("view", [texts.REM_LIST, texts.REM_NEW], horizontal=True,
                    key="rem_view", label_visibility="collapsed")
    if view == texts.REM_NEW:
        _new_view()
    else:
        _list_view()
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()
