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

# Each group: (group name or None, [(item, unit, base cost, markup, quantity scale)])
GROUPS = [
    ("Plastic bags", [
        ("Small", "pack", 3.0, 1.35, 4),
        ("Medium", "pack", 4.5, 1.35, 4),
        ("Large", "pack", 6.5, 1.35, 4),
        ("Black", "pack", 5.0, 1.35, 4),
    ]),
    ("Personal care", [
        ("Shampoo", "box", 40.0, 1.40, 1),
        ("Soap", "box", 12.0, 1.35, 1),
        ("Toothpaste", "box", 25.0, 1.30, 1),
    ]),
    ("Cleaning", [
        ("Detergent", "bag", 55.0, 1.25, 1),
        ("Bleach", "box", 18.0, 1.30, 1),
    ]),
    (None, [  # an item with no group
        ("Batteries", "box", 30.0, 1.30, 1),
    ]),
]
SUPPLIERS = ["Lviv Cosmetics", "Kyiv Wholesale", "Odesa Imports"]
CUSTOMERS = ["Corner Store", "Mini Market", "Fresh Mart", "City Pharmacy", "Green Shop"]
MONTHS = [(2026, 9), (2026, 10), (2026, 11)]

# How each shop pays. Corner Store pays in full on the day of each sale.
# The others settle up once a month: (share of what they owe, first day, last day).
CASH_CUSTOMERS = {"Corner Store"}
SETTLEMENTS = {
    "Mini Market": (1.0, 24, 28),    # pays everything, near the end of the month
    "Fresh Mart": (0.6, 15, 25),     # pays about 60% of what it owes
    "City Pharmacy": (0.8, 5, 12),   # pays 80% early in the month
    "Green Shop": (0.3, 18, 22),     # pays a little in the first month, then stops
}

def generate_trades(rng, specs, suppliers, customers):
    """Create purchases and sales. A sale is only kept if enough
    stock exists on that day, so the data is always valid."""
    events = []  # (date, order, kind, data)

    for product, base_cost, markup, scale in specs:
        # Every item is bought from two companies; the second charges a bit more.
        supplier_a, supplier_b = rng.sample(suppliers, 2)
        b_factor = round(rng.uniform(1.04, 1.10), 2)

        for step, (year, month) in enumerate(MONTHS):
            drift = 1 + 0.04 * step  # prices rise a little each month
            cost = round(base_cost * drift * rng.uniform(0.97, 1.03), 2)
            list_price = round(base_cost * drift * markup, 2)

            for supplier, factor, day in (
                (supplier_a, 1.0, rng.randint(1, 4)),
                (supplier_b, b_factor, rng.randint(14, 17)),
            ):
                events.append((datetime.date(year, month, day), 0, "purchase", {
                    "product_id": product.id,
                    "supplier_id": supplier.id,
                    "quantity": float(rng.randint(10, 20) * scale),
                    "unit_cost": round(cost * factor, 2),
                }))

            for _ in range(rng.randint(8, 12)):
                events.append((datetime.date(year, month, rng.randint(3, 28)), 1, "sale", {
                    "product_id": product.id,
                    "customer_id": rng.choice(customers).id,
                    "quantity": float(rng.randint(1, 5) * scale),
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
    for index, (year, month) in enumerate(MONTHS):
        rows.append({"date": datetime.date(year, month, 1), "category": "Rent",
                     "description": "Warehouse rent", "amount": 600.0})
        rows.append({"date": datetime.date(year, month, 5), "category": "Salaries",
                     "description": "Monthly salaries", "amount": 900.0})
        rows.append({"date": datetime.date(year, month, 10), "category": "Electricity",
                     "description": "Electricity bill", "amount": round(rng.uniform(90, 160), 2)})
        for _ in range(rng.randint(3, 5)):
            rows.append({"date": datetime.date(year, month, rng.randint(3, 27)),
                         "category": "Gas", "description": "Delivery van fuel",
                         "amount": round(rng.uniform(25, 60), 2)})
        if index != 1:  # no repairs in the middle month
            rows.append({"date": datetime.date(year, month, rng.randint(8, 24)),
                         "category": "Vehicle maintenance",
                         "description": "Van service and repairs",
                         "amount": round(rng.uniform(60, 180), 2)})
    return rows

def generate_payments(rng, sales, customers):
    """Create payments that follow each shop's habits."""
    payments = []
    for customer in customers:
        own_sales = [s for s in sales if s["customer_id"] == customer.id]

        if customer.name in CASH_CUSTOMERS:
            for sale in own_sales:
                payments.append({
                    "date": sale["date"],
                    "customer_id": customer.id,
                    "amount": round(sale["quantity"] * sale["unit_price"], 2),
                    "note": "Paid at time of sale",
                })
        elif customer.name in SETTLEMENTS:
            share, first_day, last_day = SETTLEMENTS[customer.name]
            paid = 0.0
            for year, month in MONTHS:
                pay_date = datetime.date(year, month, rng.randint(first_day, last_day))
                bought = sum(
                    s["quantity"] * s["unit_price"] for s in own_sales if s["date"] <= pay_date
                )
                amount = round((bought - paid) * share, 2)
                if amount > 0:
                    payments.append({
                        "date": pay_date,
                        "customer_id": customer.id,
                        "amount": amount,
                        "note": "Monthly payment",
                    })
                    paid += amount
                if customer.name == "Green Shop":
                    break  # pays only once
    return payments

def generate_reminders(customers):
    """A few reminders around today's date, so the home page has something to show."""
    today = datetime.date.today()
    shop = {c.name: c.id for c in customers}

    def day(offset):
        return today + datetime.timedelta(days=offset)

    return [
        {"due_date": day(-1), "customer_id": shop["Fresh Mart"],
         "text": "Collect the signed delivery note from Fresh Mart"},
        {"due_date": day(0), "customer_id": shop["Corner Store"],
         "text": "Corner Store needs 5 boxes of shampoo today"},
        {"due_date": day(1), "customer_id": shop["Mini Market"],
         "text": "Mini Market is asking for 20 packs of large plastic bags"},
        {"due_date": day(3),
         "text": "Call Lviv Cosmetics about the late delivery"},
        {"due_date": day(5), "kind": "payment", "amount": 500.0,
         "customer_id": shop["Green Shop"],
         "text": "Green Shop promised to pay part of its debt"},
    ]

def reset_database(db):
    for model in (models.Reminder, models.Payment, models.Sale, models.Purchase, models.Expense,
                models.Customer, models.Supplier, models.Product, models.ProductGroup):
        db.query(model).delete()
    db.commit()


def main():
    tables = (models.Reminder, models.Payment, models.ProductGroup, models.Product,
            models.Supplier, models.Customer, models.Purchase, models.Sale, models.Expense)
    
    parser = argparse.ArgumentParser(description="Fill the database with sample data.")
    parser.add_argument("--reset", action="store_true",
                        help="delete ALL existing data before seeding")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        tables = (models.ProductGroup, models.Product, models.Supplier,
                  models.Customer, models.Purchase, models.Sale, models.Expense)
        if any(db.query(model).count() for model in tables):
            if not args.reset:
                print("The database already has data. Nothing was changed.")
                print("Run 'python seed.py --reset' to delete it and start fresh.")
                return
            reset_database(db)

        rng = random.Random(42)  # fixed seed: everyone gets the same data

        groups = {name: models.ProductGroup(name=name) for name, _ in GROUPS if name}
        suppliers = [models.Supplier(name=n) for n in SUPPLIERS]
        customers = [models.Customer(name=n) for n in CUSTOMERS]
        db.add_all(list(groups.values()) + suppliers + customers)
        db.flush()  # gives every row its id

        specs = []
        for group_name, items in GROUPS:
            group_id = groups[group_name].id if group_name else None
            for name, unit, base_cost, markup, scale in items:
                product = models.Product(name=name, unit=unit, group_id=group_id)
                db.add(product)
                specs.append((product, base_cost, markup, scale))
        db.flush()

        purchases, sales = generate_trades(rng, specs, suppliers, customers)
        expenses = generate_expenses(rng)
        payments = generate_payments(rng, sales, customers)
        reminders = generate_reminders(customers)

        db.add_all([models.Purchase(**p) for p in purchases])
        db.add_all([models.Sale(**s) for s in sales])
        db.add_all([models.Expense(**e) for e in expenses])
        db.add_all([models.Payment(**p) for p in payments])
        db.add_all([models.Reminder(**r) for r in reminders])
        db.commit()

        print(f"Done: {len(groups)} groups, {len(specs)} items, {len(suppliers)} suppliers, "
              f"{len(customers)} customers, {len(purchases)} purchases, "
              f"{len(sales)} sales, {len(expenses)} expenses, {len(payments)} payments, "
              f"{len(reminders)} reminders.")
    finally:
        db.close()

if __name__ == "__main__":
    main()