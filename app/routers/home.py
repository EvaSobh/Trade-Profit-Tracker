import datetime
from dataclasses import asdict
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import accounts, analytics, config, models, schemas
from app.database import get_db

router = APIRouter(tags=["home"])


def reminder_dict(reminder):
    return schemas.ReminderOut.model_validate(reminder).model_dump()


@router.get("/home")
def get_home(as_of: Optional[datetime.date] = None, db: Session = Depends(get_db)):
    """Everything the home page needs, in one call.
    as_of lets you look at any past day (reminder statuses always use today's date)."""
    today = as_of or datetime.date.today()
    data = analytics.load_report_data(db)

    # Reminders
    open_reminders = (
        db.query(models.Reminder)
        .filter(models.Reminder.done.is_(False))
        .order_by(models.Reminder.due_date, models.Reminder.id)
        .all()
    )
    agenda = analytics.group_agenda(open_reminders, today)

    # Debts and payment promises
    debts = accounts.outstanding_debts(db, today)
    balances = {row["customer_id"]: row["balance"] for row in debts["customers"]}
    promises = analytics.payment_promises(open_reminders, data.payments, balances, today)
    broken = [p for p in promises if p["days_until"] < 0 and p["progress"] != "kept"]

    # Stock
    stock = analytics.low_stock(
        data, today, config.LOW_STOCK_DAYS, config.LOW_STOCK_WINDOW_DAYS
    )

    # This month so far, and last month
    month_start = today.replace(day=1)
    last_month_end = month_start - datetime.timedelta(days=1)
    this_month = analytics.summarize_period(data, month_start, today)
    last_month = analytics.summarize_period(data, last_month_end.replace(day=1), last_month_end)

    same_days_end = min(
    last_month_end.replace(day=1) + datetime.timedelta(days=today.day - 1), last_month_end
    )
    last_month_to_date = analytics.summarize_period(
        data, last_month_end.replace(day=1), same_days_end
    )
    return {
        "as_of": today,
        "needs_attention": {
            "overdue_reminders": agenda["counts"]["overdue"],
            "reminders_today": agenda["counts"]["today"],
            "reminders_tomorrow": agenda["counts"]["tomorrow"],
            "broken_promises": len(broken),
            "shops_owing": len(debts["customers"]),
            "total_owed": debts["total_owed"],
            "out_of_stock": sum(1 for item in stock if item["status"] == "out"),
            "low_stock": sum(1 for item in stock if item["status"] == "low"),
        },
        "agenda": {
            **{
                name: [reminder_dict(r) for r in agenda[name]]
                for name in ("overdue", "today", "tomorrow", "next_7_days", "later")
            },
            "counts": agenda["counts"],
        },
        "payment_promises": promises,
        "debts": {
            "total_owed": debts["total_owed"],
            "shops_owing": len(debts["customers"]),
            "oldest_debt_days": max(
                (row["days_outstanding"] for row in debts["customers"]), default=0
            ),
            "top_debtors": [
                {
                    "customer_id": row["customer_id"],
                    "customer_name": row["customer_name"],
                    "balance": row["balance"],
                    "days_outstanding": row["days_outstanding"],
                }
                for row in debts["customers"][:3]
            ],
        },
        "low_stock": stock,
        "this_month": asdict(this_month),
        "last_month": asdict(last_month),
        "last_month_to_date": asdict(last_month_to_date),
    }