import datetime
from collections import defaultdict

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models

AGE_BUCKETS = ("0-30", "31-60", "61-90", "90+")


def customer_balances(db: Session):
    """One row per customer: total sales, total paid, and what they owe.
    A positive balance means the shop owes money. Biggest debts first."""
    sales_totals = {
        customer_id: total
        for customer_id, total in db.query(
            models.Sale.customer_id,
            func.sum(models.Sale.quantity * models.Sale.unit_price),
        )
        .group_by(models.Sale.customer_id)
        .all()
    }
    paid_totals = {
        customer_id: total
        for customer_id, total in db.query(
            models.Payment.customer_id, func.sum(models.Payment.amount)
        )
        .group_by(models.Payment.customer_id)
        .all()
    }

    rows = []
    for customer in db.query(models.Customer).all():
        total_sales = sales_totals.get(customer.id) or 0.0
        total_paid = paid_totals.get(customer.id) or 0.0
        rows.append(
            {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "total_sales": round(total_sales, 2),
                "total_paid": round(total_paid, 2),
                "balance": round(total_sales - total_paid, 2),
            }
        )

    rows.sort(key=lambda row: row["balance"], reverse=True)
    return rows


def customer_statement(db: Session, customer, date_from=None, date_to=None):
    """Every sale and payment of one shop in date order, with a running balance.
    With date_from, the statement starts from the balance at that date."""
    sales = db.query(models.Sale).filter(models.Sale.customer_id == customer.id).all()
    payments = (
        db.query(models.Payment).filter(models.Payment.customer_id == customer.id).all()
    )

    # (date, order, id, description, debit, credit). On the same day,
    # sales (0) are listed before payments (1).
    entries = []
    for sale in sales:
        entries.append(
            (
                sale.date,
                0,
                sale.id,
                f"{sale.product.display_name} x {sale.quantity:g} @ {sale.unit_price:.2f}",
                round(sale.quantity * sale.unit_price, 2),
                0.0,
            )
        )
    for payment in payments:
        entries.append(
            (payment.date, 1, payment.id, payment.note or "Payment", 0.0, round(payment.amount, 2))
        )
    entries.sort(key=lambda e: (e[0], e[1], e[2]))

    balance = 0.0
    opening_balance = 0.0
    total_debit = 0.0
    total_credit = 0.0
    lines = []

    for entry_date, kind, _, description, debit, credit in entries:
        if date_to is not None and entry_date > date_to:
            break
        balance = round(balance + debit - credit, 2)
        if date_from is not None and entry_date < date_from:
            opening_balance = balance  # before the range: only moves the opening balance
            continue
        total_debit += debit
        total_credit += credit
        lines.append(
            {
                "date": entry_date,
                "type": "sale" if kind == 0 else "payment",
                "description": description,
                "debit": debit,
                "credit": credit,
                "balance": balance,
            }
        )

    return {
        "customer_id": customer.id,
        "customer_name": customer.name,
        "date_from": date_from,
        "date_to": date_to,
        "opening_balance": opening_balance,
        "total_sales": round(total_debit, 2),
        "total_paid": round(total_credit, 2),
        "closing_balance": balance,
        "lines": lines,
    }


def age_bucket(days: int) -> str:
    if days <= 30:
        return "0-30"
    if days <= 60:
        return "31-60"
    if days <= 90:
        return "61-90"
    return "90+"


def outstanding_debts(db: Session, as_of: datetime.date, sort_by: str = "amount"):
    """Who owes money on the given date, and how old the debt is.
    Payments are applied to the oldest sales first."""
    sales_by_customer = defaultdict(list)
    sales = (
        db.query(models.Sale)
        .filter(models.Sale.date <= as_of)
        .order_by(models.Sale.date, models.Sale.id)
        .all()
    )
    for sale in sales:
        sales_by_customer[sale.customer_id].append(sale)

    paid = defaultdict(float)
    for payment in db.query(models.Payment).filter(models.Payment.date <= as_of).all():
        paid[payment.customer_id] += payment.amount

    names = {c.id: c.name for c in db.query(models.Customer).all()}

    rows = []
    for customer_id, customer_sales in sales_by_customer.items():
        money_left = paid[customer_id]
        buckets = {name: 0.0 for name in AGE_BUCKETS}
        oldest_unpaid = None
        owed = 0.0

        for sale in customer_sales:
            sale_total = sale.quantity * sale.unit_price
            covered = min(sale_total, money_left)
            money_left -= covered
            unpaid = sale_total - covered
            if unpaid > 0.005:
                days = (as_of - sale.date).days
                buckets[age_bucket(days)] += unpaid
                owed += unpaid
                if oldest_unpaid is None:
                    oldest_unpaid = sale.date

        if owed > 0.005:
            rows.append(
                {
                    "customer_id": customer_id,
                    "customer_name": names.get(customer_id, "unknown"),
                    "balance": round(owed, 2),
                    "oldest_unpaid_date": oldest_unpaid,
                    "days_outstanding": (as_of - oldest_unpaid).days,
                    "age_buckets": {k: round(v, 2) for k, v in buckets.items()},
                }
            )

    if sort_by == "age":
        rows.sort(key=lambda row: row["days_outstanding"], reverse=True)
    else:
        rows.sort(key=lambda row: row["balance"], reverse=True)

    return {
        "as_of": as_of,
        "total_owed": round(sum(row["balance"] for row in rows), 2),
        "customers": rows,
    }