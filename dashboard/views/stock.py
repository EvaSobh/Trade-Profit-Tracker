"""Stock: what is in the warehouse (searchable), and adding or hiding items and groups."""
import html

import streamlit as st

from dashboard import api, forms, texts
from dashboard.format import qty as fmt_qty

VIEWS = [texts.ST_VIEW, texts.ST_NEW_ITEM, texts.ST_NEW_GROUP, texts.ST_HIDE_ITEM]


@st.cache_data(ttl=20)
def _catalog():
    return api.get("/products"), api.get("/product-groups")


def _item_row(item: dict, unit: str, low) -> str:
    status = "out" if item["in_stock"] <= 0 else (low["status"] if low else "")
    note = ""
    if status == "out":
        note = f'<br><small class="out">{texts.ST_OUT}</small>'
    css = f"amt {status}".strip()
    return (f'<div class="line"><div><b>{html.escape(item["product_name"])}</b>{note}</div>'
            f'<div class="{css}">{fmt_qty(item["in_stock"])} {html.escape(unit)}</div></div>')


def _stock_view():
    try:
        groups = api.get("/stock/groups")
        products, _ = _catalog()
        low = {r["product_id"]: r for r in api.get("/home")["low_stock"]}
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    units = {p["id"]: p["unit"] for p in products}

    out_count = sum(1 for r in low.values() if r["status"] == "out")
    low_count = sum(1 for r in low.values() if r["status"] == "low")
    if out_count:
        st.markdown(f'<div class="item red">{texts.ST_OUT_COUNT} {out_count}</div>',
                    unsafe_allow_html=True)
    if low_count:
        st.markdown(f'<div class="item">{texts.ST_LOW_COUNT} {low_count}</div>',
                    unsafe_allow_html=True)
    if not (out_count or low_count):
        st.markdown(f'<div class="ok">{texts.ST_ALL_OK}</div>', unsafe_allow_html=True)

    query = st.text_input(texts.ST_SEARCH, key="stock_q").strip().casefold()
    shown = 0
    for group in groups:
        items = [i for i in group["items"] if query in i["product_name"].casefold()]
        if not items:
            continue
        shown += len(items)
        flagged = any(i["product_id"] in low or i["in_stock"] <= 0 for i in items)
        label = f'{"⚠️ " if flagged else ""}{group["group_name"]} ({len(items)})'
        with st.expander(label, expanded=bool(query) or flagged):
            for item in items:
                st.markdown(_item_row(item, units.get(item["product_id"], ""),
                                      low.get(item["product_id"])), unsafe_allow_html=True)
    if not shown:
        st.info(texts.ST_NO_MATCH if query else texts.ST_NONE)


def _new_group_view():
    n = forms.form_number("group")
    name = st.text_input(texts.GROUP_NAME, key=f"gr_n_{n}").strip()
    problem = None if name else texts.NEED_NAME
    if problem:
        st.warning(problem)
    forms.submit(texts.SAVE_GROUP, name="group", problem=problem, path="/product-groups",
                 body={"name": name}, message=f"{texts.GROUP_SAVED} {name}")


def _new_item_view():
    try:
        products, groups = _catalog()
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    n = forms.form_number("item")
    group_names = {g["id"]: g["name"] for g in groups}
    NEW = "__new__"

    name = st.text_input(texts.ITEM_NAME, key=f"it_n_{n}").strip()
    unit_choices = sorted({p["unit"] for p in products}) or ["box"]
    unit = st.selectbox(texts.UNIT, unit_choices + [NEW], key=f"it_u_{n}",
                        format_func=lambda u: texts.NEW_UNIT if u == NEW else u)
    if unit == NEW:
        unit = st.text_input(texts.NEW_UNIT_NAME, key=f"it_un_{n}").strip()
    group_id = st.selectbox(texts.GROUP, [None] + list(group_names), key=f"it_g_{n}",
                            format_func=lambda g: texts.NO_GROUP if g is None else group_names[g])

    problem = None if (name and unit) else texts.NEED_NAME
    if problem:
        st.warning(problem)
    forms.submit(texts.SAVE_ITEM, name="item", problem=problem, path="/products",
                 body={"name": name, "unit": unit, "group_id": group_id},
                 message=f"{texts.ITEM_SAVED} {name}")


def _hide_item_view():
    try:
        products, _ = _catalog()
        stock = {r["product_id"]: r["in_stock"] for r in api.get("/stock")}
    except Exception:
        st.error(texts.ERR_SERVER)
        return
    active = [p for p in products if not p.get("archived")]
    if not active:
        st.info(texts.NO_ITEMS_TO_HIDE)
        return
    n = forms.form_number("archive")
    by_id = {p["id"]: p for p in active}
    product_id = st.selectbox(texts.ITEM, list(by_id), key=f"ar_p_{n}",
                              format_func=lambda i: by_id[i]["display_name"])
    st.caption(texts.HIDE_HINT)
    left = stock.get(product_id, 0)
    if left > 0:
        st.warning(f'{texts.HIDE_STILL} {fmt_qty(left)} {by_id[product_id]["unit"]}')
    forms.submit(texts.HIDE_BTN, name="archive", problem=None,
                 path=f"/products/{product_id}/archive", body={},
                 message=f'{texts.HIDDEN_MSG} {by_id[product_id]["display_name"]}')


def render():
    st.title(texts.STOCK)
    for name in ("group", "item", "archive"):
        forms.flash(name)

    # A radio with a key remembers the choice across reruns (st.tabs would forget it).
    view = st.radio("view", VIEWS, horizontal=True, key="stock_view", label_visibility="collapsed")
    if view == texts.ST_NEW_ITEM:
        _new_item_view()
    elif view == texts.ST_NEW_GROUP:
        _new_group_view()
    elif view == texts.ST_HIDE_ITEM:
        _hide_item_view()
    else:
        _stock_view()
    st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")


render()
