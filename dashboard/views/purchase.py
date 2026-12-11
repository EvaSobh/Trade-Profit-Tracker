"""Record a purchase from a supplier, or opening stock."""
import datetime

import streamlit as st

from dashboard import api, forms, texts
from dashboard.format import line_total, money, money_ltr
from dashboard.format import qty as fmt_qty

NAME = "purchase"


@st.cache_data(ttl=20)
def _lists():
    return api.get("/suppliers"), api.get("/products")


def render():
    st.title(texts.PURCHASE)
    forms.flash(NAME)

    try:
        suppliers, products = _lists()
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    if not products:
        st.warning(texts.NO_ITEMS)
        return

    n = forms.form_number(NAME)
    item_by_id = {p["id"]: p for p in products}
    supplier_names = {s["id"]: s["name"] for s in suppliers}

    is_opening = st.checkbox(texts.OPENING, key=f"pur_open_{n}")
    supplier_id = None
    if is_opening:
        st.caption(texts.OPENING_HINT)
    elif supplier_names:
        supplier_id = st.selectbox(texts.SUPPLIER, list(supplier_names),
                                   format_func=supplier_names.get, key=f"pur_s_{n}")
    else:
        st.warning(texts.NO_SUPPLIERS)

    product_id = st.selectbox(texts.ITEM, list(item_by_id),
                              format_func=lambda i: item_by_id[i]["display_name"],
                              key=f"pur_p_{n}")

    last = None
    if supplier_id is not None:
        try:
            rows = api.get("/purchases", product_id=product_id, supplier_id=supplier_id)
            if rows:
                last = max(rows, key=lambda r: (r["date"], r["id"]))["unit_cost"]
        except Exception:
            pass

    quantity = st.number_input(texts.QTY, min_value=0.0, value=0.0, step=1.0, format="%g",
                               key=f"pur_q_{n}")
    cost = st.number_input(texts.UNIT_COST, min_value=0.0, value=float(last or 0.0), step=0.5,
                           format="%.2f", key=f"pur_u_{n}_{supplier_id}_{product_id}")
    if last:
        st.caption(f"{texts.LAST_COST}: {money_ltr(last)}")

    today = datetime.date.today()
    date = st.date_input(texts.DATE, value=today, max_value=today, key=f"pur_d_{n}")

    total = line_total(quantity, cost)
    st.markdown(
        f'<div class="total-card"><span>{texts.TOTAL}</span><span class="v">{money(total)}</span></div>',
        unsafe_allow_html=True,
    )

    problem = None
    if not is_opening and supplier_id is None:
        problem = texts.NO_SUPPLIERS
    elif quantity <= 0 or cost <= 0:
        problem = texts.NEED_QTY_PRICE
    if problem:
        st.warning(problem)

    who = texts.OPENING if is_opening else supplier_names.get(supplier_id, "")
    forms.submit(
        texts.SAVE_PURCHASE, name=NAME, problem=problem, path="/purchases",
        body={"date": date.isoformat(), "product_id": product_id, "supplier_id": supplier_id,
              "quantity": quantity, "unit_cost": cost, "is_opening": is_opening},
        message=f"{texts.PURCHASE_SAVED} {who} · "
                f"{item_by_id[product_id]['display_name']} · "
                f"{fmt_qty(quantity)} × {money(cost)} = {money(total)}",
    )
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()
