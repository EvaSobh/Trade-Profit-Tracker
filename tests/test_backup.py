import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app import backup
from app.database import Base


def empty_engine():
    new_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=new_engine)
    return new_engine


def test_backup_and_restore_give_back_exactly_the_same_data(
    client, engine, basics, buy, sell, tmp_path
):
    buy("2026-12-01", 10, 8)
    sell("2026-12-03", 5, 15, amount_paid=30)
    client.post("/expenses", json={"date": "2026-12-04", "category": "Gas", "amount": 20})
    client.post("/reminders", json={"due_date": "2026-12-10", "text": "Call the supplier"})
    original = backup.export_all(engine)

    path = backup.write_json(original, tmp_path / "backup.json", "test")
    loaded = backup.read_json(path)

    fresh = empty_engine()
    counts = backup.restore_all(fresh, loaded)

    assert backup.export_all(fresh) == original
    assert counts["sales"] == 1
    assert counts["payments"] == 1  # the amount paid at the time of the sale
    assert counts["expenses"] == 1


def test_restore_refuses_a_database_that_already_has_data(engine, basics):
    original = backup.export_all(engine)

    with pytest.raises(RuntimeError, match="already has data"):
        backup.restore_all(engine, original)


def test_a_random_file_is_not_accepted_as_a_backup(tmp_path):
    other = tmp_path / "other.json"
    other.write_text('{"hello": 1}', encoding="utf-8")

    with pytest.raises(ValueError):
        backup.read_json(other)