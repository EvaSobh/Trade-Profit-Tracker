from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models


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