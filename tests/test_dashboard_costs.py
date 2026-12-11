from dashboard.costs import average_cost


def buy(id, date, qty, cost):
    return {"id": id, "date": date, "quantity": qty, "unit_cost": cost}


def sell(id, date, qty):
    return {"id": id, "date": date, "quantity": qty}


def test_never_bought():
    assert average_cost([], []) is None


def test_weighted_average():
    purchases = [buy(1, "2026-11-01", 10, 10.0), buy(2, "2026-11-05", 10, 20.0)]
    assert average_cost(purchases, []) == 15.0


def test_sales_do_not_change_average_but_reduce_stock():
    purchases = [buy(1, "2026-11-01", 10, 10.0), buy(2, "2026-11-10", 10, 20.0)]
    sales = [sell(1, "2026-11-05", 10)]  # sold everything before the second purchase
    assert average_cost(purchases, sales) == 20.0


def test_same_day_purchase_counts_before_sale():
    assert average_cost([buy(1, "2026-11-01", 5, 8.0)], [sell(1, "2026-11-01", 5)]) == 8.0