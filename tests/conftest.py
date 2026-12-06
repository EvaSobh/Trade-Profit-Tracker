
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db


@pytest.fixture()
def engine():
    """A brand-new, empty, in-memory database."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture()
def client(engine):
    """A test client that uses that database."""
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()

@pytest.fixture
def basics(client):
    product = client.post("/products", json={"name": "Test Potato"})
    supplier = client.post("/suppliers", json={"name": "Test Supplier"})
    customer = client.post("/customers", json={"name": "Test Customer"})

    assert product.status_code == 201, product.text
    assert supplier.status_code == 201, supplier.text
    assert customer.status_code == 201, customer.text

    return {
        "product_id": product.json()["id"],
        "supplier_id": supplier.json()["id"],
        "customer_id": customer.json()["id"],
    }


@pytest.fixture
def buy(client, basics):
    def _buy(date, quantity, unit_cost):
        response = client.post(
            "/purchases",
            json={
                "date": date,
                "product_id": basics["product_id"],
                "supplier_id": basics["supplier_id"],
                "quantity": quantity,
                "unit_cost": unit_cost,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _buy


@pytest.fixture
def sell(client, basics):
    def _sell(date, quantity, unit_price, amount_paid=0):
        response = client.post(
            "/sales",
            json={
                "date": date,
                "product_id": basics["product_id"],
                "customer_id": basics["customer_id"],
                "quantity": quantity,
                "unit_price": unit_price,
                "amount_paid": amount_paid,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _sell
