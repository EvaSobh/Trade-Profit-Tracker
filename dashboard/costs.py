def average_cost(purchases, sales):
    """purchases: dicts with date, id, quantity, unit_cost. sales: dicts with date, id, quantity.
    Returns the current moving-average cost per unit, or None if never bought."""
    events = [(p["date"], 0, p["id"], p) for p in purchases]
    events += [(s["date"], 1, s["id"], s) for s in sales]
    events.sort(key=lambda e: e[:3])  # same day: purchases count before sales

    stock, avg, bought_any = 0.0, 0.0, False
    for _, kind, _, row in events:
        qty = float(row["quantity"])
        if kind == 0:
            bought_any = True
            total = stock + qty
            avg = (stock * avg + qty * float(row["unit_cost"])) / total if total else avg
            stock = total
        else:
            stock = max(stock - qty, 0.0)
    return round(avg, 2) if bought_any else None
