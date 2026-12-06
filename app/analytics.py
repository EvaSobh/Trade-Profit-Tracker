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
    suppliers: list


def load_report_data(db: Session) -> ReportData:
    return ReportData(
        sales=calculate_sale_results(db),
        purchases=db.query(models.Purchase).all(),
        expenses=db.query(models.Expense).all(),
        payments=db.query(models.Payment).all(),
        products=db.query(models.Product).all(),
        customers=db.query(models.Customer).all(),
        groups=db.query(models.ProductGroup).all(),
        suppliers=db.query(models.Supplier).all(),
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
    for customer in data.customers:
        if customer.opening_balance and customer.opening_date and customer.opening_date <= as_of:
            balance[customer.id] = balance.get(customer.id, 0.0) + customer.opening_balance
    return round(sum(value for value in balance.values() if value > 0.005), 2)


def summarize_period(data: ReportData, date_from: datetime.date, date_to: datetime.date):
    """All the key numbers for any period. Both dates are included."""
    sales = [s for s in data.sales if date_from <= s.date <= date_to]
    revenue = sum(s.revenue for s in sales)
    cogs = sum(s.cost for s in sales)

    purchases_total = sum(
        p.quantity * p.unit_cost
        for p in data.purchases
        if date_from <= p.date <= date_to and not p.is_opening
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

# ---------- Supplier reports ----------


def supplier_report(
    data: ReportData,
    date_from: datetime.date,
    date_to: datetime.date,
    level: str = "item",
):
    """How much was bought from each company, and which items it was."""
    purchases = [
        p for p in data.purchases if date_from <= p.date <= date_to and not p.is_opening
    ]

    supplier_names = {s.id: s.name for s in data.suppliers}
    group_of = {p.id: p.group_id for p in data.products}
    if level == "group":
        line_names = {g.id: g.name for g in data.groups}
        line_names[None] = "Ungrouped"
    else:
        line_names = {p.id: p.display_name for p in data.products}

    totals = {supplier_id: {"spent": 0.0, "quantity": 0.0, "count": 0, "lines": {}}
              for supplier_id in supplier_names}
    for p in purchases:
        amount = p.quantity * p.unit_cost
        supplier = totals.setdefault(
            p.supplier_id, {"spent": 0.0, "quantity": 0.0, "count": 0, "lines": {}}
        )
        supplier["spent"] += amount
        supplier["quantity"] += p.quantity
        supplier["count"] += 1

        key = group_of.get(p.product_id) if level == "group" else p.product_id
        line = supplier["lines"].setdefault(key, {"spent": 0.0, "quantity": 0.0})
        line["spent"] += amount
        line["quantity"] += p.quantity

    total_spent = sum(s["spent"] for s in totals.values())

    rows = []
    for supplier_id, supplier in totals.items():
        lines = []
        for key, line in supplier["lines"].items():
            lines.append(
                {
                    "id": key,
                    "name": line_names.get(key, "unknown"),
                    "quantity": line["quantity"],
                    "spent": round(line["spent"], 2),
                    "average_price": (
                        round(line["spent"] / line["quantity"], 2) if level == "item" else None
                    ),
                    "share_of_supplier_pct": (
                        round(line["spent"] / supplier["spent"] * 100, 1)
                        if supplier["spent"] else None
                    ),
                }
            )
        lines.sort(key=lambda line: line["name"].casefold())
        lines.sort(key=lambda line: line["spent"], reverse=True)

        rows.append(
            {
                "id": supplier_id,
                "name": supplier_names.get(supplier_id, "unknown"),
                "spent": round(supplier["spent"], 2),
                "quantity": supplier["quantity"],
                "purchases_count": supplier["count"],
                "share_of_total_pct": (
                    round(supplier["spent"] / total_spent * 100, 1) if total_spent else None
                ),
                "lines": lines,
            }
        )

    rows.sort(key=lambda row: row["name"].casefold())
    rows.sort(key=lambda row: row["spent"], reverse=True)

    return {
        "date_from": date_from,
        "date_to": date_to,
        "level": level,
        "total_spent": round(total_spent, 2),
        "suppliers": rows,
    }


def price_comparison(data: ReportData, date_from: datetime.date, date_to: datetime.date):
    """For every item: what each company charged, who is cheapest,
    and how much could have been saved by always buying at the lowest average price."""
    purchases = [
        p for p in data.purchases if date_from <= p.date <= date_to and not p.is_opening
    ]

    supplier_names = {s.id: s.name for s in data.suppliers}
    item_names = {p.id: p.display_name for p in data.products}

    # product -> supplier -> totals
    table = {}
    for p in purchases:
        entry = table.setdefault(p.product_id, {}).setdefault(
            p.supplier_id,
            {"spent": 0.0, "quantity": 0.0, "last": (datetime.date.min, 0), "last_price": 0.0},
        )
        entry["spent"] += p.quantity * p.unit_cost
        entry["quantity"] += p.quantity
        if (p.date, p.id) > entry["last"]:
            entry["last"] = (p.date, p.id)
            entry["last_price"] = p.unit_cost

    items = []
    score = {}  # supplier -> how many items it is cheapest for / compared on
    for product_id, by_supplier in table.items():
        rows = []
        for supplier_id, entry in by_supplier.items():
            rows.append(
                {
                    "supplier_id": supplier_id,
                    "supplier_name": supplier_names.get(supplier_id, "unknown"),
                    "quantity": entry["quantity"],
                    "spent": round(entry["spent"], 2),
                    "average_price": round(entry["spent"] / entry["quantity"], 2),
                    "last_price": round(entry["last_price"], 2),
                    "last_purchase_date": entry["last"][0],
                }
            )
        rows.sort(key=lambda r: (r["average_price"], r["supplier_name"].casefold()))

        cheapest = rows[0]["average_price"]
        comparable = len(rows) >= 2
        savings = 0.0
        for row in rows:
            row["is_cheapest"] = comparable and row["average_price"] == cheapest
            row["price_vs_cheapest_pct"] = (
                round((row["average_price"] - cheapest) / cheapest * 100, 1) if cheapest else None
            )
            savings += (row["average_price"] - cheapest) * row["quantity"]

        if comparable:
            for row in rows:
                stats = score.setdefault(
                    row["supplier_id"],
                    {"supplier_name": row["supplier_name"], "items_compared": 0, "items_cheapest": 0},
                )
                stats["items_compared"] += 1
                if row["is_cheapest"]:
                    stats["items_cheapest"] += 1

        items.append(
            {
                "product_id": product_id,
                "product_name": item_names.get(product_id, "unknown"),
                "comparable": comparable,
                "cheapest_supplier": rows[0]["supplier_name"] if comparable else None,
                "potential_savings": round(savings, 2),
                "suppliers": rows,
            }
        )

    items.sort(key=lambda i: i["product_name"].casefold())
    items.sort(key=lambda i: i["potential_savings"], reverse=True)

    for stats in score.values():
        stats["cheapest_rate_pct"] = round(stats["items_cheapest"] / stats["items_compared"] * 100, 1)
    summary = sorted(
        score.values(),
        key=lambda s: (-s["cheapest_rate_pct"], -s["items_cheapest"], s["supplier_name"].casefold()),
    )
    return {
        "date_from": date_from,
        "date_to": date_to,
        "total_potential_savings": round(sum(i["potential_savings"] for i in items), 2),
        "supplier_scores": summary,
        "items": items,
    }

# ---------- Expense reports ----------


def _months_between(date_from: datetime.date, date_to: datetime.date):
    """Every (year, month) from the month of date_from to the month of date_to."""
    year, month = date_from.year, date_from.month
    while (year, month) <= (date_to.year, date_to.month):
        yield year, month
        month += 1
        if month == 13:
            year, month = year + 1, 1


def expense_summary(data: ReportData, date_from: datetime.date, date_to: datetime.date):
    """Total spent per category for any period, compared with the previous period."""
    prev_from, prev_to = previous_period(date_from, date_to)

    def totals_for(start, end):
        result = {}
        for e in data.expenses:
            if start <= e.date <= end:
                row = result.setdefault(
                    e.category.casefold(),
                    {"name": e.category, "total": 0.0, "count": 0, "last": e.date},
                )
                row["total"] += e.amount
                row["count"] += 1
                row["last"] = max(row["last"], e.date)
        return result

    current = totals_for(date_from, date_to)
    previous = totals_for(prev_from, prev_to)
    total = sum(row["total"] for row in current.values())
    previous_total = sum(row["total"] for row in previous.values())

    rows = []
    for key in set(current) | set(previous):
        now = current.get(key)
        before = previous.get(key)
        now_total = now["total"] if now else 0.0
        before_total = before["total"] if before else 0.0
        rows.append(
            {
                "category": (now or before)["name"],
                "total": round(now_total, 2),
                "entries": now["count"] if now else 0,
                "average_per_entry": round(now_total / now["count"], 2) if now else None,
                "share_pct": round(now_total / total * 100, 1) if total else None,
                "last_date": now["last"] if now else None,
                "previous_total": round(before_total, 2),
                "change": round(now_total - before_total, 2),
                "change_pct": percent_change(now_total, before_total),
            }
        )
    rows.sort(key=lambda row: row["category"].casefold())
    rows.sort(key=lambda row: row["total"], reverse=True)

    return {
        "date_from": date_from,
        "date_to": date_to,
        "previous_from": prev_from,
        "previous_to": prev_to,
        "total": round(total, 2),
        "previous_total": round(previous_total, 2),
        "change_pct": percent_change(total, previous_total),
        "categories": rows,
    }


def expense_detail(
    data: ReportData, category: str, date_from: datetime.date, date_to: datetime.date
):
    """One category in detail: totals, month by month, and every single entry."""
    wanted = category.strip().casefold()
    entries = [
        e for e in data.expenses
        if e.category.casefold() == wanted and date_from <= e.date <= date_to
    ]
    entries.sort(key=lambda e: (e.date, e.id), reverse=True)

    monthly = {key: 0.0 for key in _months_between(date_from, date_to)}
    for e in entries:
        monthly[(e.date.year, e.date.month)] += e.amount

    total = sum(e.amount for e in entries)
    prev_from, prev_to = previous_period(date_from, date_to)
    previous_total = sum(
        e.amount for e in data.expenses
        if e.category.casefold() == wanted and prev_from <= e.date <= prev_to
    )

    return {
        "category": entries[0].category if entries else category.strip().capitalize(),
        "date_from": date_from,
        "date_to": date_to,
        "total": round(total, 2),
        "entries": len(entries),
        "average_per_entry": round(total / len(entries), 2) if entries else None,
        "previous_from": prev_from,
        "previous_to": prev_to,
        "previous_total": round(previous_total, 2),
        "change": round(total - previous_total, 2),
        "change_pct": percent_change(total, previous_total),
        "months": [
            {"year": year, "month": month, "total": round(amount, 2)}
            for (year, month), amount in monthly.items()
        ],
        "items": [
            {"id": e.id, "date": e.date, "description": e.description, "amount": round(e.amount, 2)}
            for e in entries
        ],
    }


def expense_categories(expenses: list, defaults: list):
    """The categories to offer in a dropdown: the standard ones first,
    then any others that have been used."""
    used = {}
    for e in expenses:
        row = used.setdefault(e.category.casefold(), {"name": e.category, "entries": 0})
        row["entries"] += 1

    rows = []
    for name in defaults:
        rows.append(
            {
                "name": name,
                "is_default": True,
                "entries": used.pop(name.casefold(), {"entries": 0})["entries"],
            }
        )
    for row in sorted(used.values(), key=lambda r: r["name"].casefold()):
        rows.append({"name": row["name"], "is_default": False, "entries": row["entries"]})
    return rows

# ---------- Home page helpers ----------


def group_agenda(reminders: list, today: datetime.date):
    """Sort open reminders into overdue / today / tomorrow / next 7 days / later."""
    groups = {"overdue": [], "today": [], "tomorrow": [], "next_7_days": [], "later": []}
    for reminder in reminders:
        days = (reminder.due_date - today).days
        if days < 0:
            groups["overdue"].append(reminder)
        elif days == 0:
            groups["today"].append(reminder)
        elif days == 1:
            groups["tomorrow"].append(reminder)
        elif days <= 7:
            groups["next_7_days"].append(reminder)
        else:
            groups["later"].append(reminder)
    return {**groups, "counts": {name: len(items) for name, items in groups.items()}}


def low_stock(
    data: ReportData,
    as_of: datetime.date,
    low_days: int = 7,
    window_days: int = 30,
):
    """Items that will run out soon, judged by how fast they have been selling.
    An item is 'low' when its stock covers fewer than low_days of recent sales,
    and 'out' when it is gone. Items that haven't sold lately are not listed."""
    window_start = as_of - datetime.timedelta(days=window_days - 1)

    bought, sold, recent = {}, {}, {}
    for p in data.purchases:
        if p.date <= as_of:
            bought[p.product_id] = bought.get(p.product_id, 0.0) + p.quantity
    for s in data.sales:
        if s.date <= as_of:
            sold[s.product_id] = sold.get(s.product_id, 0.0) + s.quantity
            if s.date >= window_start:
                recent[s.product_id] = recent.get(s.product_id, 0.0) + s.quantity

    rows = []
    for product in data.products:
        if product.archived:
            continue
        in_stock = bought.get(product.id, 0.0) - sold.get(product.id, 0.0)
        recent_units = recent.get(product.id, 0.0)
        if recent_units <= 0:
            continue  # nothing sold lately, so nothing urgent

        daily_rate = recent_units / window_days
        days_left = max(in_stock, 0.0) / daily_rate
        if in_stock <= 0:
            status = "out"
        elif days_left < low_days:
            status = "low"
        else:
            continue

        rows.append(
            {
                "product_id": product.id,
                "name": product.display_name,
                "unit": product.unit,
                "in_stock": in_stock,
                "units_sold_recently": recent_units,
                "days_left": round(days_left, 1),
                "status": status,
            }
        )

    rows.sort(key=lambda row: row["name"].casefold())
    rows.sort(key=lambda row: (row["status"] != "out", row["days_left"]))
    return rows


def payment_promises(reminders: list, payments: list, balances: dict, today: datetime.date):
    """Open 'shop promised to pay' reminders, with what the shop has paid since
    the promise was made and what it still owes."""
    rows = []
    for reminder in reminders:
        if reminder.kind != "payment" or reminder.done:
            continue

        paid_since = sum(
            p.amount
            for p in payments
            if p.customer_id == reminder.customer_id and reminder.created_on <= p.date <= today
        )
        if reminder.amount:
            if paid_since >= reminder.amount - 0.005:
                progress = "kept"
            elif paid_since > 0:
                progress = "partly"
            else:
                progress = "waiting"
        else:
            progress = "kept" if paid_since > 0 else "waiting"

        rows.append(
            {
                "reminder_id": reminder.id,
                "customer_id": reminder.customer_id,
                "customer_name": reminder.customer.name if reminder.customer else None,
                "text": reminder.text,
                "due_date": reminder.due_date,
                "days_until": (reminder.due_date - today).days,
                "promised_amount": reminder.amount,
                "paid_since": round(paid_since, 2),
                "balance_now": round(balances.get(reminder.customer_id, 0.0), 2),
                "progress": progress,
            }
        )

    rows.sort(key=lambda row: (row["due_date"], row["reminder_id"]))
    return rows