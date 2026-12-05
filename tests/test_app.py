import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app import models


@pytest.fixture
def client():
    # Create an isolated temporary SQLite database for testing.
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200


def test_settings(client):
    response = client.get("/settings")
    assert response.status_code == 200


def test_expenses(client):
    response = client.get("/expenses")
    assert response.status_code == 200


def test_reminders(client):
    response = client.get("/reminders")
    assert response.status_code == 200


def test_payments(client):
    response = client.get("/payments")
    assert response.status_code == 200


def test_monthly_report(client):
    response = client.get(
        "/reports/monthly",
        params={"year": 2026, "month": 11},
    )
    assert response.status_code == 200


def test_profit_by_product(client):
    response = client.get(
        "/reports/by-product",
        params={"year": 2026, "month": 11},
    )
    assert response.status_code == 200


def test_profit_by_customer(client):
    response = client.get(
        "/reports/by-customer",
        params={"year": 2026, "month": 11},
    )
    assert response.status_code == 200


def test_expenses_by_category(client):
    response = client.get(
        "/reports/expenses",
        params={"year": 2026, "month": 11},
    )
    assert response.status_code == 200


def test_profit_by_group(client):
    response = client.get(
        "/reports/by-group",
        params={"year": 2026, "month": 11},
    )
    assert response.status_code == 200


def test_yearly_report(client):
    response = client.get(
        "/reports/yearly",
        params={"year": 2026},
    )
    assert response.status_code == 200
