"""Fill the database with realistic sample data.

Usage:
    python seed.py            # only works on an empty database
    python seed.py --reset    # deletes ALL existing data first
"""
import argparse
import datetime
import random

from app import models
from app.database import Base, SessionLocal, engine

# name, unit, base cost, markup
PRODUCTS = [
    ("Shampoo", "box", 40.0, 1.40),
    ("Soap", "box", 12.0, 1.35),
    ("Toothpaste", "box", 25.0, 1.30),
    ("Detergent", "bag", 55.0, 1.25),
]
SUPPLIERS = ["Lviv Cosmetics", "Kyiv Wholesale", "Odesa Imports"]
CUSTOMERS = ["Corner Store", "Mini Market", "Fresh Mart", "City Pharmacy", "Green Shop"]
MONTHS = [(2026, 9), (2026, 10), (2026, 11)]


def generate_trades(rng, specs, suppliers, customers):
    """Create purchases and sales. A sale is only kept if enough
    stock exists on that day, so the data is always valid."""
    events = []  # (date, order, kind, data)

    for product, base_cost, markup in specs:
        for step, (year, month) in enumerate(MONTHS):
            drift = 1 + 0.04 * step  # prices rise a little each month
            cost = round(base_cost * drift * rng.uniform(0.97, 1.03), 2)
            list_price = round(base_cost * drift * markup, 2)

            for day in (rng.randint(1, 4), rng.randint(14, 17)):
                events.append((datetime.date(year, month, day), 0, "purchase", {
                    "product_id": product.id,
                    "supplier_id": rng.choice(suppliers).id,
                    "quantity": float(rng.randint(10, 20)),
                    "unit_cost": cost,
                }))

            for _ in range(rng.randint(8, 12)):
                events.append((datetime.date(year, month, rng.randint(3, 28)), 1, "sale", {
                    "product_id": product.id,
                    "customer_id": rng.choice(customers).id,
                    "quantity": float(rng.randint(1, 5)),
                    "unit_price": round(list_price * rng.choice([1.0, 1.0, 0.97]), 2),
                }))

    events.sort(key=lambda e: (e[0], e[1]))

    stock = {}
    purchases, sales = [], []
    for event_date, _, kind, data in events:
        pid = data["product_id"]
        if kind == "purchase":
            stock[pid] = stock.get(pid, 0) + data["quantity"]
            purchases.append({"date": event_date, **data})
        elif data["quantity"] <= stock.get(pid, 0):
            stock[pid] -= data["quantity"]
            sales.append({"date": event_date, **data})
    return purchases, sales


def generate_expenses(rng):
    rows = []
    for year, month in MONTHS:
        rows.append({"date": datetime.date(year, month, 1), "category": "Rent",
                     "description": "Warehouse rent", "amount": 300.0})
        rows.append({"date": datetime.date(year, month, 5), "category": "Salaries",
                     "description": "Monthly salaries", "amount": 400.0})
        rows.append({"date": datetime.date(year, month, 10), "category": "Electricity",
                     "description": "Electricity bill", "amount": round(rng.uniform(50, 90), 2)})
        for _ in range(rng.randint(2, 4)):
            rows.append({"date": datetime.date(year, month, rng.randint(3, 27)),
                         "category": "Transport", "description": "Delivery fuel",
                         "amount": round(rng.uniform(20, 50), 2)})
    return rows


def reset_database(db):
    for model in (models.Sale, models.Purchase, models.Expense,
                  models.Customer, models.Supplier, models.Product):
        db.query(model).delete()
    db.commit()


def main():
    parser = argparse.ArgumentParser(description="Fill the database with sample data.")
    parser.add_argument("--reset", action="store_true",
                        help="delete ALL existing data before seeding")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        tables = (models.Product, models.Supplier, models.Customer,
                  models.Purchase, models.Sale, models.Expense)
        if any(db.query(model).count() for model in tables):
            if not args.reset:
                print("The database already has data. Nothing was changed.")
                print("Run 'python seed.py --reset' to delete it and start fresh.")
                return
            reset_database(db)

        rng = random.Random(42)  # fixed seed: everyone gets the same data

        products = [models.Product(name=n, unit=u) for n, u, _, _ in PRODUCTS]
        suppliers = [models.Supplier(name=n) for n in SUPPLIERS]
        customers = [models.Customer(name=n) for n in CUSTOMERS]
        db.add_all(products + suppliers + customers)
        db.flush()  # gives every row its id

        specs = [(p, cost, markup) for p, (_, _, cost, markup) in zip(products, PRODUCTS)]
        purchases, sales = generate_trades(rng, specs, suppliers, customers)
        expenses = generate_expenses(rng)

        db.add_all([models.Purchase(**p) for p in purchases])
        db.add_all([models.Sale(**s) for s in sales])
        db.add_all([models.Expense(**e) for e in expenses])
        db.commit()

        print(f"Done: {len(products)} products, {len(suppliers)} suppliers, "
              f"{len(customers)} customers, {len(purchases)} purchases, "
              f"{len(sales)} sales, {len(expenses)} expenses.")
    finally:
        db.close()


if __name__ == "__main__":
    main()