# Profit and monthly calculations

import datetime
from dataclasses import dataclass, asdict

from sqlalchemy.orm import Session

from app import models

from app.accounts import outstanding_debts

@dataclass
class SaleResult:
    sale_id: int
    date: datetime.date
    product_id: int
    customer_id: int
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
                    customer_id=row.customer_id,
                    quantity=row.quantity,
                    revenue=row.quantity * row.unit_price,
                    cost=row.quantity * cost_now,
                )
            )
            stock[pid] = qty_on_hand - row.quantity

    return results

@dataclass
class MonthSummary:
    year: int
    month: int
    revenue: float
    money_received: float
    still_owed: float
    cost_of_goods_sold: float
    gross_profit: float
    expenses_total: float
    net_profit: float
    purchases_total: float
    cash_flow: float
    units_sold: float
    sales_count: int


def month_range(year: int, month: int):
    """Return (first day of the month, first day of the next month)."""
    start = datetime.date(year, month, 1)
    if month == 12:
        end = datetime.date(year + 1, 1, 1)
    else:
        end = datetime.date(year, month + 1, 1)
    return start, end


def previous_month(year: int, month: int):
    if month == 1:
        return year - 1, 12
    return year, month - 1


def percent_change(new: float, old: float):
    """Percent change from old to new, or None if old is 0."""
    if old == 0:
        return None
    return round((new - old) / abs(old) * 100, 1)


def summarize_month(db: Session, year: int, month: int, sale_results):
    start, end = month_range(year, month)

    month_sales = [r for r in sale_results if start <= r.date < end]
    revenue = sum(r.revenue for r in month_sales)
    cogs = sum(r.cost for r in month_sales)
    units_sold = sum(r.quantity for r in month_sales)

    purchases = (
        db.query(models.Purchase)
        .filter(
            models.Purchase.date >= start,
            models.Purchase.date < end,
            models.Purchase.is_opening.is_(False),
        )
        .all()
    )
    purchases_total = sum(p.quantity * p.unit_cost for p in purchases)

    expenses = (
        db.query(models.Expense)
        .filter(models.Expense.date >= start, models.Expense.date < end)
        .all()
    )
    expenses_total = sum(e.amount for e in expenses)

    payments = (
        db.query(models.Payment)
        .filter(models.Payment.date >= start, models.Payment.date < end)
        .all()
    )
    money_received = sum(p.amount for p in payments)

    month_end = end - datetime.timedelta(days=1)
    still_owed = outstanding_debts(db, month_end)["total_owed"]

    return MonthSummary(
        year=year,
        month=month,
        revenue=round(revenue, 2),
        money_received=round(money_received, 2),
        still_owed=round(still_owed, 2),
        cost_of_goods_sold=round(cogs, 2),
        gross_profit=round(revenue - cogs, 2),
        expenses_total=round(expenses_total, 2),
        net_profit=round(revenue - cogs - expenses_total, 2),
        purchases_total=round(purchases_total, 2),
        cash_flow=round(money_received - purchases_total - expenses_total, 2),
        units_sold=units_sold,
        sales_count=len(month_sales),
    )


def monthly_report(db: Session, year: int, month: int):
    sale_results = calculate_sale_results(db)
    prev_year, prev_month = previous_month(year, month)

    current = summarize_month(db, year, month, sale_results)
    previous = summarize_month(db, prev_year, prev_month, sale_results)

    return {
        "current": asdict(current),
        "previous": asdict(previous),
        "changes": {
            "revenue_change_pct": percent_change(current.revenue, previous.revenue),
            "money_received_change_pct": percent_change(
                current.money_received, previous.money_received
            ),
            "still_owed_change": round(current.still_owed - previous.still_owed, 2),
            "gross_profit_change": round(
                current.gross_profit - previous.gross_profit, 2
            ),
            "gross_profit_change_pct": percent_change(
                current.gross_profit, previous.gross_profit
            ),
            "expenses_change_pct": percent_change(
                current.expenses_total, previous.expenses_total
            ),
            "net_profit_change": round(current.net_profit - previous.net_profit, 2),
            "net_profit_change_pct": percent_change(
                current.net_profit, previous.net_profit
            ),
        },
    }

def _accumulate(results, key_of):
    """Add up revenue, cost and units per key (a product, customer or group)."""
    groups = {}
    for r in results:
        group = groups.setdefault(key_of(r), {"revenue": 0.0, "cost": 0.0, "units": 0.0})
        group["revenue"] += r.revenue
        group["cost"] += r.cost
        group["units"] += r.quantity
    return groups


def _build_rows(groups, names):
    rows = []
    for key, group in groups.items():
        profit = group["revenue"] - group["cost"]
        rows.append(
            {
                "id": key,
                "name": names.get(key, "unknown"),
                "units_sold": group["units"],
                "revenue": round(group["revenue"], 2),
                "cost_of_goods_sold": round(group["cost"], 2),
                "profit": round(profit, 2),
                "margin_pct": (
                    round(profit / group["revenue"] * 100, 1)
                    if group["revenue"]
                    else None
                ),
            }
        )
    rows.sort(key=lambda row: row["profit"], reverse=True)
    return rows


def profit_breakdown(db: Session, year: int, month: int, by: str):
    """Profit per customer, per item, or per group (with its items nested)
    for one month, best performers first."""
    start, end = month_range(year, month)
    results = [r for r in calculate_sale_results(db) if start <= r.date < end]

    if by == "customer":
        names = {c.id: c.name for c in db.query(models.Customer).all()}
        return _build_rows(_accumulate(results, lambda r: r.customer_id), names)

    products = db.query(models.Product).all()
    item_names = {p.id: p.display_name for p in products}
    items = _build_rows(_accumulate(results, lambda r: r.product_id), item_names)
    if by == "product":
        return items

    # by == "group": roll the items up, and keep them underneath for drill-down
    group_of = {p.id: p.group_id for p in products}
    group_names = {g.id: g.name for g in db.query(models.ProductGroup).all()}
    group_names[None] = "Ungrouped"
    rows = _build_rows(_accumulate(results, lambda r: group_of.get(r.product_id)), group_names)
    for row in rows:
        row["items"] = [item for item in items if group_of.get(item["id"]) == row["id"]]
    return rows

def expenses_by_category(db: Session, year: int, month: int):
    """Total expenses per category for one month, biggest first."""
    start, end = month_range(year, month)
    expenses = (
        db.query(models.Expense)
        .filter(models.Expense.date >= start, models.Expense.date < end)
        .all()
    )

    totals = {}
    for e in expenses:
        totals[e.category] = totals.get(e.category, 0.0) + e.amount

    rows = [{"category": c, "total": round(t, 2)} for c, t in totals.items()]
    rows.sort(key=lambda row: row["total"], reverse=True)
    return rows