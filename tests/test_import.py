import datetime

import pytest
from sqlalchemy.orm import Session

from app import importer

OPENING_DATE = datetime.date(2026, 12, 7)


def write(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8")


def run_import(engine, folder):
    with Session(engine) as db:
        plan = importer.build_plan(db, folder, OPENING_DATE)
        if not plan.errors:
            importer.apply_plan(db, plan, OPENING_DATE)
        return plan


def test_import_creates_items_shops_and_opening_entries(client, engine, tmp_path):
    write(
        tmp_path,
        "products.csv",
        "group,item,unit,opening_quantity,opening_cost\n"
        "Plastic bags,Small,pack,40,3.00\n"
        "Plastic bags,Large,pack,0,\n"
        ",Batteries,box,10,30\n",
    )
    write(tmp_path, "suppliers.csv", "name\nLviv Cosmetics\n")
    write(tmp_path, "customers.csv", "name,opening_balance\nCorner Store,250\nMini Market,\n")

    plan = run_import(engine, tmp_path)

    assert plan.errors == []
    stock = {row["product_name"]: row["in_stock"] for row in client.get("/stock").json()}
    assert stock == {"Plastic bags - Small": 40, "Plastic bags - Large": 0, "Batteries": 10}
    balances = {
        row["customer_name"]: row["balance"] for row in client.get("/customers/balances").json()
    }
    assert balances == {"Corner Store": 250, "Mini Market": 0}

    report = client.get(
        "/reports/summary", params={"date_from": "2026-12-01", "date_to": "2026-12-31"}
    ).json()["current"]
    assert report["purchases_total"] == 0  # opening stock is not money spent
    assert report["revenue"] == 0
    assert report["still_owed"] == 250


def test_import_with_problems_changes_nothing(client, engine, tmp_path):
    write(
        tmp_path,
        "products.csv",
        "group,item,unit,opening_quantity,opening_cost\n"
        "Bags,Small,pack,abc,3\n"   # not a number
        "Bags,Large,pack,5,\n"      # stock but no cost
        "Bags,Small,pack,1,2\n",    # repeated
    )

    with Session(engine) as db:
        plan = importer.build_plan(db, tmp_path, OPENING_DATE)
        assert len(plan.errors) == 3
        with pytest.raises(ValueError):
            importer.apply_plan(db, plan, OPENING_DATE)

    assert client.get("/products").json() == []


def test_importing_the_same_files_twice_adds_nothing_new(client, engine, tmp_path):
    write(
        tmp_path,
        "products.csv",
        "group,item,unit,opening_quantity,opening_cost\nBags,Small,pack,10,5\n",
    )

    run_import(engine, tmp_path)
    second = run_import(engine, tmp_path)

    assert second.items == []
    assert len(second.warnings) == 1
    assert len(client.get("/products").json()) == 1
    assert client.get("/stock").json()[0]["in_stock"] == 10  # not 20