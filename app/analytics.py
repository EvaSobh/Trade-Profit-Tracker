import calendar
import datetime
from dataclasses import dataclass, asdict

from sqlalchemy.orm import Session

from app import models
from app.reports import calculate_sale_results, percent_change, _accumulate, _build_rows


@dataclass
class ReportData:
    """Everything the reports need, loaded from the database once."""
    sales: list      # SaleResult objects (with revenue and cost already worked out)
    purchases: list
    expenses: list
    payments: list
    products: list
    customers: list
    groups: list


def load_report_data(db: Session) -> ReportData:
    return ReportData(
        sales=calculate_sale_results(db),
        purchases=db.query(models.Purchase).all(),
        expenses=db.query(models.Expense).all(),
        payments=db.query(models.Payment).all(),
        products=db.query(models.Product).all(),
        customers=db.query(models.Customer).all(),
        groups=db.query(models.ProductGroup).all(),
    )


@dataclass
class PeriodSummary:
    date_from: datetime.date
    date_to: datetime.date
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


def owed_as_of(data: ReportData, as_of: datetime.date) -> float:
    """Total that shops owe on a given date (shops that overpaid are not counted)."""
    balance = {}
    for sale in data.sales:
        if sale.date <= as_of:
            balance[sale.customer_id] = balance.get(sale.customer_id, 0.0) + sale.revenue
    for payment in data.payments:
        if payment.date <= as_of:
            balance[payment.customer_id] = balance.get(payment.customer_id, 0.0) - payment.amount
    return round(sum(value for value in balance.values() if value > 0.005), 2)


def summarize_period(data: ReportData, date_from: datetime.date, date_to: datetime.date):
    """All the key numbers for any period. Both dates are included."""
    sales = [s for s in data.sales if date_from <= s.date <= date_to]
    revenue = sum(s.revenue for s in sales)
    cogs = sum(s.cost for s in sales)

    purchases_total = sum(
        p.quantity * p.unit_cost for p in data.purchases if date_from <= p.date <= date_to
    )
    expenses_total = sum(e.amount for e in data.expenses if date_from <= e.date <= date_to)
    money_received = sum(p.amount for p in data.payments if date_from <= p.date <= date_to)

    return PeriodSummary(
        date_from=date_from,
        date_to=date_to,
        revenue=round(revenue, 2),
        money_received=round(money_received, 2),
        still_owed=owed_as_of(data, date_to),
        cost_of_goods_sold=round(cogs, 2),
        gross_profit=round(revenue - cogs, 2),
        expenses_total=round(expenses_total, 2),
        net_profit=round(revenue - cogs - expenses_total, 2),
        purchases_total=round(purchases_total, 2),
        cash_flow=round(money_received - purchases_total - expenses_total, 2),
        units_sold=sum(s.quantity for s in sales),
        sales_count=len(sales),
    )


def previous_period(date_from: datetime.date, date_to: datetime.date):
    """The period to compare with: the previous calendar month for a full month,
    the previous year for a full year, otherwise the same number of days just before."""
    last_day = calendar.monthrange(date_from.year, date_from.month)[1]
    full_month = (
        date_from.day == 1
        and date_to.year == date_from.year
        and date_to.month == date_from.month
        and date_to.day == last_day
    )
    if full_month:
        prev_to = date_from - datetime.timedelta(days=1)
        return prev_to.replace(day=1), prev_to

    full_year = (
        date_from == datetime.date(date_from.year, 1, 1)
        and date_to == datetime.date(date_from.year, 12, 31)
    )
    if full_year:
        year = date_from.year - 1
        return datetime.date(year, 1, 1), datetime.date(year, 12, 31)

    length = (date_to - date_from).days + 1
    prev_to = date_from - datetime.timedelta(days=1)
    return prev_to - datetime.timedelta(days=length - 1), prev_to


def build_changes(current: PeriodSummary, previous: PeriodSummary):
    return {
        "revenue_change_pct": percent_change(current.revenue, previous.revenue),
        "money_received_change_pct": percent_change(
            current.money_received, previous.money_received
        ),
        "still_owed_change": round(current.still_owed - previous.still_owed, 2),
        "gross_profit_change": round(current.gross_profit - previous.gross_profit, 2),
        "gross_profit_change_pct": percent_change(
            current.gross_profit, previous.gross_profit
        ),
        "expenses_change_pct": percent_change(
            current.expenses_total, previous.expenses_total
        ),
        "net_profit_change": round(current.net_profit - previous.net_profit, 2),
        "net_profit_change_pct": percent_change(current.net_profit, previous.net_profit),
    }


def compare_periods(data: ReportData, date_from: datetime.date, date_to: datetime.date):
    prev_from, prev_to = previous_period(date_from, date_to)
    current = summarize_period(data, date_from, date_to)
    previous = summarize_period(data, prev_from, prev_to)
    return {
        "current": asdict(current),
        "previous": asdict(previous),
        "changes": build_changes(current, previous),
    }


def yearly_report(data: ReportData, year: int):
    """A whole year: totals, a row for each month, and a comparison with last year."""
    months = []
    for month in range(1, 13):
        first = datetime.date(year, month, 1)
        last = datetime.date(year, month, calendar.monthrange(year, month)[1])
        row = asdict(summarize_period(data, first, last))
        row["month"] = month
        months.append(row)

    totals = summarize_period(data, datetime.date(year, 1, 1), datetime.date(year, 12, 31))
    previous = summarize_period(
        data, datetime.date(year - 1, 1, 1), datetime.date(year - 1, 12, 31)
    )

    active = [
        m for m in months
        if m["revenue"] or m["expenses_total"] or m["purchases_total"]
    ]
    best = max(active, key=lambda m: m["net_profit"], default=None)
    worst = min(active, key=lambda m: m["net_profit"], default=None)

    return {
        "year": year,
        "totals": asdict(totals),
        "previous_year": asdict(previous),
        "changes": build_changes(totals, previous),
        "months": months,
        "best_month": {"month": best["month"], "net_profit": best["net_profit"]} if best else None,
        "worst_month": {"month": worst["month"], "net_profit": worst["net_profit"]} if worst else None,
    }


# ---------- Rankings: best sellers, best shops ----------

SORT_KEYS = {"profit": "profit", "revenue": "revenue", "units": "units_sold"}


def _zero():
    return {"revenue": 0.0, "cost": 0.0, "units": 0.0}


def _sort_rows(rows, sort_by, order):
    metric = SORT_KEYS[sort_by]
    rows.sort(key=lambda row: row["name"].casefold())  # ties end up in alphabetical order
    rows.sort(key=lambda row: row[metric], reverse=(order == "best"))


def ranking(
    data: ReportData,
    date_from: datetime.date,
    date_to: datetime.date,
    subject: str,
    sort_by: str = "profit",
    level: str = "item",
    order: str = "best",
    limit: int = 10,
):
    """Rank products (subject='product') or shops (subject='customer') for any period.
    Things that sold nothing are included, so 'worst' shows what isn't moving."""
    results = [r for r in data.sales if date_from <= r.date <= date_to]

    if subject == "customer":
        names = {c.id: c.name for c in data.customers}
        totals = _accumulate(results, lambda r: r.customer_id)
        for key in names:
            totals.setdefault(key, _zero())
        rows = _build_rows(totals, names)
    else:
        item_names = {p.id: p.display_name for p in data.products}
        group_of = {p.id: p.group_id for p in data.products}

        item_totals = _accumulate(results, lambda r: r.product_id)
        for product in data.products:
            if not product.archived:
                item_totals.setdefault(product.id, _zero())
        items = _build_rows(item_totals, item_names)

        if level == "group":
            group_names = {g.id: g.name for g in data.groups}
            group_names[None] = "Ungrouped"
            group_totals = _accumulate(results, lambda r: group_of.get(r.product_id))
            for group in data.groups:
                if not group.archived:
                    group_totals.setdefault(group.id, _zero())
            rows = _build_rows(group_totals, group_names)
            for row in rows:
                row["items"] = [i for i in items if group_of.get(i["id"]) == row["id"]]
                _sort_rows(row["items"], sort_by, order)
        else:
            rows = items

    _sort_rows(rows, sort_by, order)

    total_revenue = sum(row["revenue"] for row in rows)
    for position, row in enumerate(rows, start=1):
        row["rank"] = position
        row["share_of_revenue_pct"] = (
            round(row["revenue"] / total_revenue * 100, 1) if total_revenue else None
        )

    return {
        "date_from": date_from,
        "date_to": date_to,
        "sort_by": sort_by,
        "order": order,
        "rows": rows[:limit],
    }