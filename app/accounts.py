import datetime
from collections import defaultdict

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models

AGE_BUCKETS = ("0-30", "31-60", "61-90", "90+")


def customer_balances(db: Session):
    """One row per customer: opening balance, total sales, total paid, and what they owe.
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
        opening = customer.opening_balance or 0.0
        total_sales = sales_totals.get(customer.id) or 0.0
        total_paid = paid_totals.get(customer.id) or 0.0
        rows.append(
            {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "opening_balance": round(opening, 2),
                "total_sales": round(total_sales, 2),
                "total_paid": round(total_paid, 2),
                "balance": round(opening + total_sales - total_paid, 2),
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

    # (date, order, id, description, debit, credit). On the same day the opening
    # balance (-1) comes first, then sales (0), then payments (1).
    entries = []
    if customer.opening_balance and customer.opening_date:
        amount = round(customer.opening_balance, 2)
        entries.append(
            (customer.opening_date, -1, 0, "Opening balance", max(amount, 0.0), max(-amount, 0.0))
        )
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

    line_types = {-1: "opening", 0: "sale", 1: "payment"}

    balance = 0.0
    brought_forward = 0.0
    opening_entry = 0.0
    total_sales = 0.0
    total_paid = 0.0
    lines = []

    for entry_date, kind, _, description, debit, credit in entries:
        if date_to is not None and entry_date > date_to:
            break
        balance = round(balance + debit - credit, 2)
        if date_from is not None and entry_date < date_from:
            brought_forward = balance  # before the range: only moves the starting balance
            continue
        if kind == -1:
            opening_entry = round(debit - credit, 2)
        else:
            total_sales += debit
            total_paid += credit
        lines.append(
            {
                "date": entry_date,
                "type": line_types[kind],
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
        "brought_forward": brought_forward,
        "opening_entry": opening_entry,
        "total_sales": round(total_sales, 2),
        "total_paid": round(total_paid, 2),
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
    Payments are applied to the oldest charges first. A shop's opening balance
    counts as a charge dated on its opening date; an opening credit counts as money
    already paid."""
    charges = defaultdict(list)  # customer -> [(date, order, id, amount)]
    sales = db.query(models.Sale).filter(models.Sale.date <= as_of).all()
    for sale in sales:
        charges[sale.customer_id].append(
            (sale.date, 1, sale.id, sale.quantity * sale.unit_price)
        )

    paid = defaultdict(float)
    for payment in db.query(models.Payment).filter(models.Payment.date <= as_of).all():
        paid[payment.customer_id] += payment.amount

    customers = db.query(models.Customer).all()
    names = {c.id: c.name for c in customers}
    for customer in customers:
        if (
            customer.opening_balance
            and customer.opening_date
            and customer.opening_date <= as_of
        ):
            if customer.opening_balance > 0:
                charges[customer.id].append((customer.opening_date, 0, 0, customer.opening_balance))
            else:
                paid[customer.id] += -customer.opening_balance

    rows = []
    for customer_id, customer_charges in charges.items():
        money_left = paid[customer_id]
        buckets = {name: 0.0 for name in AGE_BUCKETS}
        oldest_unpaid = None
        owed = 0.0

        for charge_date, _, _, charge_total in sorted(customer_charges):
            covered = min(charge_total, money_left)
            money_left -= covered
            unpaid = charge_total - covered
            if unpaid > 0.005:
                days = (as_of - charge_date).days
                buckets[age_bucket(days)] += unpaid
                owed += unpaid
                if oldest_unpaid is None:
                    oldest_unpaid = charge_date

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