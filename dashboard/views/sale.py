"""Record a sale: pick shop and item, type quantity and price, save."""
import datetime

import streamlit as st

from dashboard import api, forms, texts
from dashboard.costs import average_cost
from dashboard.format import line_total, money, money_ltr
from dashboard.format import qty as fmt_qty

NAME = "sale"


@st.cache_data(ttl=20)
def _lists():
    return api.get("/customers"), api.get("/products")


def _stock_by_product() -> dict:
    """{product_id: in_stock}. /stock returns groups that each hold items."""
    result = {}
    for group in api.get("/stock"):
        for item in group.get("items", [group]):
            if "product_id" in item:
                result[item["product_id"]] = item["in_stock"]
    return result


@st.cache_data(ttl=20)
def _item_history(product_id: int):
    """This item's sales and its current average cost (one fetch for both)."""
    sales = api.get("/sales", product_id=product_id)
    purchases = api.get("/purchases", product_id=product_id)
    return sales, average_cost(purchases, sales)


def render():
    st.title(texts.SALE)
    forms.flash(NAME)

    try:
        customers, products = _lists()
        stock = _stock_by_product()
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    if not customers:
        st.warning(texts.NO_SHOPS)
        return
    if not products:
        st.warning(texts.NO_ITEMS)
        return

    n = forms.form_number(NAME)
    shop_names = {c["id"]: c["name"] for c in customers}
    item_by_id = {p["id"]: p for p in products}

    customer_id = st.selectbox(texts.SHOP, list(shop_names), format_func=shop_names.get,
                               key=f"sale_c_{n}")
    product_id = st.selectbox(texts.ITEM, list(item_by_id),
                              format_func=lambda i: item_by_id[i]["display_name"],
                              key=f"sale_p_{n}")

    available = float(stock.get(product_id, 0))
    unit = item_by_id[product_id]["unit"]
    st.caption(f"{texts.IN_STOCK}: {fmt_qty(available)} {unit}")

    try:
        item_sales, cost = _item_history(product_id)
    except Exception:
        item_sales, cost = [], None
    mine = [r for r in item_sales if r["customer"]["id"] == customer_id]
    last = max(mine, key=lambda r: (r["date"], r["id"]))["unit_price"] if mine else None

    quantity = st.number_input(texts.QTY, min_value=0.0, value=0.0, step=1.0, format="%g",
                               key=f"sale_q_{n}")
    # The key holds the shop and item, so changing them loads that shop's last price.
    price = st.number_input(texts.PRICE, min_value=0.0, value=float(last or 0.0), step=0.5,
                            format="%.2f", key=f"sale_u_{n}_{customer_id}_{product_id}")
    if last:
        st.caption(f"{texts.LAST_PRICE}: {money_ltr(last)}")
    if cost is not None:
        st.caption(f"{texts.COST_NOW}: {money_ltr(cost)}")

    today = datetime.date.today()
    date = st.date_input(texts.DATE, value=today, max_value=today, key=f"sale_d_{n}")

    total = line_total(quantity, price)
    st.markdown(
        f'<div class="total-card"><span>{texts.TOTAL}</span><span class="v">{money(total)}</span></div>',
        unsafe_allow_html=True,
    )

    problem, hint = None, None
    if quantity <= 0 or price <= 0:
        problem = texts.NEED_QTY_PRICE
    elif quantity > available:
        problem = texts.ERR_OVER_STOCK
    elif cost is not None and price < cost:
        loss = round((cost - price) * quantity, 2)
        st.warning(f"{texts.BELOW_COST} {money_ltr(loss)}")
        if not st.checkbox(texts.CONFIRM_LOSS, key=f"sale_ok_{n}_{customer_id}_{product_id}"):
            problem, hint = texts.NEED_CONFIRM, True
    if problem:
        (st.caption if hint else st.warning)(problem)

    forms.submit(
        texts.SAVE_SALE, name=NAME, problem=problem, path="/sales",
        body={"date": date.isoformat(), "product_id": product_id,
              "customer_id": customer_id, "quantity": quantity, "unit_price": price},
        message=f"{texts.SALE_SAVED} {shop_names[customer_id]} · "
                f"{item_by_id[product_id]['display_name']} · "
                f"{fmt_qty(quantity)} × {money(price)} = {money(total)}",
    )
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()
