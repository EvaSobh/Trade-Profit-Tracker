# Profit and monthly calculations

import datetime
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import models


@dataclass
class SaleResult:
    sale_id: int
    date: datetime.date
    product_id: int
    quantity: float
    revenue: float
    cost: float

    @property
    def profit(self) -> float:
        return self.revenue - self.cost


def calculate_sale_results(db: Session) -> list[SaleResult]:
    """Replay all purchases and sales in date order and work out
    the revenue, cost and profit of every sale (moving average cost)."""
    purchases = db.query(models.Purchase).all()
    sales = db.query(models.Sale).all()

    # Each event: (date, order, id, kind, row). On the same date,
    # purchases (0) are processed before sales (1).
    events = [(p.date, 0, p.id, "purchase", p) for p in purchases]
    events += [(s.date, 1, s.id, "sale", s) for s in sales]
    events.sort(key=lambda e: (e[0], e[1], e[2]))

    stock = {}      # product_id -> quantity on hand
    avg_cost = {}   # product_id -> current average cost per unit
    results = []

    for _, _, _, kind, row in events:
        pid = row.product_id
        qty_on_hand = stock.get(pid, 0.0)
        cost_now = avg_cost.get(pid, 0.0)

        if kind == "purchase":
            total_value = qty_on_hand * cost_now + row.quantity * row.unit_cost
            new_qty = qty_on_hand + row.quantity
            avg_cost[pid] = total_value / new_qty
            stock[pid] = new_qty
        else:
            results.append(
                SaleResult(
                    sale_id=row.id,
                    date=row.date,
                    product_id=pid,
                    quantity=row.quantity,
                    revenue=row.quantity * row.unit_price,
                    cost=row.quantity * cost_now,
                )
            )
            stock[pid] = qty_on_hand - row.quantity

    return results