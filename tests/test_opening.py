def test_opening_stock_is_in_stock_but_not_in_spending(client, basics, buy, sell):
    response = client.post(
        "/purchases",
        json={
            "date": "2026-12-01",
            "product_id": basics["product_id"],
            "quantity": 20,
            "unit_cost": 8,
            "is_opening": True,
        },
    )
    assert response.status_code == 201
    assert response.json()["supplier"] is None

    buy("2026-12-02", 10, 10)  # a normal purchase: 100
    sell("2026-12-03", 5, 15)  # cost uses the average: (20 x 8 + 10 x 10) / 30

    assert client.get("/stock").json()[0]["in_stock"] == 25

    report = client.get(
        "/reports/summary", params={"date_from": "2026-12-01", "date_to": "2026-12-31"}
    ).json()["current"]
    assert report["purchases_total"] == 100  # the opening stock is not money spent
    assert report["revenue"] == 75
    assert report["cost_of_goods_sold"] == 43.33
    assert report["gross_profit"] == 31.67


def test_supplier_rules_for_opening_stock(client, basics):
    base = {
        "date": "2026-12-01",
        "product_id": basics["product_id"],
        "quantity": 5,
        "unit_cost": 8,
    }

    normal_without_supplier = client.post("/purchases", json=base)
    opening_with_supplier = client.post(
        "/purchases",
        json={**base, "is_opening": True, "supplier_id": basics["supplier_id"]},
    )

    assert normal_without_supplier.status_code == 422
    assert opening_with_supplier.status_code == 422


def test_opening_debt_is_in_the_balance_but_not_in_sales(client, basics, buy, sell):
    buy("2026-12-01", 10, 8)
    customer_id = basics["customer_id"]
    client.put(
        f"/customers/{customer_id}/opening-balance",
        json={"amount": 500, "date": "2026-12-01"},
    )
    sell("2026-12-03", 5, 15)
    client.post(
        "/payments", json={"date": "2026-12-05", "customer_id": customer_id, "amount": 200}
    )

    balance = client.get("/customers/balances").json()[0]
    assert balance["opening_balance"] == 500
    assert balance["balance"] == 375  # 500 + 75 - 200

    statement = client.get(f"/customers/{customer_id}/statement").json()
    assert [line["type"] for line in statement["lines"]] == ["opening", "sale", "payment"]
    assert statement["closing_balance"] == 375

    debts = client.get("/customers/debts", params={"as_of": "2026-12-06"}).json()
    row = debts["customers"][0]
    assert row["balance"] == 375
    assert row["oldest_unpaid_date"] == "2026-12-01"  # the opening debt is the oldest

    report = client.get(
        "/reports/summary", params={"date_from": "2026-12-01", "date_to": "2026-12-31"}
    ).json()["current"]
    assert report["revenue"] == 75  # the opening debt is not a sale
    assert report["money_received"] == 200
    assert report["still_owed"] == 375