import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.routers.transactions import get_or_404

router = APIRouter(tags=["reminders"])


@router.post("/reminders", response_model=schemas.ReminderOut, status_code=201)
def create_reminder(data: schemas.ReminderCreate, db: Session = Depends(get_db)):
    if data.customer_id is not None:
        get_or_404(db, models.Customer, data.customer_id)
    reminder = models.Reminder(**data.model_dump())
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.get("/reminders", response_model=list[schemas.ReminderOut])
def list_reminders(
    status: Literal["open", "done", "all"] = "open",
    kind: Optional[Literal["note", "payment"]] = None,
    customer_id: Optional[int] = None,
    date_from: Optional[datetime.date] = None,
    date_to: Optional[datetime.date] = None,
    db: Session = Depends(get_db),
):
    query = db.query(models.Reminder)
    if status == "open":
        query = query.filter(models.Reminder.done.is_(False))
    elif status == "done":
        query = query.filter(models.Reminder.done.is_(True))
    if kind is not None:
        query = query.filter(models.Reminder.kind == kind)
    if customer_id is not None:
        query = query.filter(models.Reminder.customer_id == customer_id)
    if date_from is not None:
        query = query.filter(models.Reminder.due_date >= date_from)
    if date_to is not None:
        query = query.filter(models.Reminder.due_date <= date_to)

    if status == "done":
        return query.order_by(models.Reminder.done_on.desc(), models.Reminder.id.desc()).all()
    return query.order_by(models.Reminder.due_date, models.Reminder.id).all()


@router.get("/reminders/agenda", response_model=schemas.AgendaOut)
def get_agenda(db: Session = Depends(get_db)):
    """Open reminders grouped for the home page: overdue, today, tomorrow, next week, later."""
    open_items = (
        db.query(models.Reminder)
        .filter(models.Reminder.done.is_(False))
        .order_by(models.Reminder.due_date, models.Reminder.id)
        .all()
    )

    groups = {"overdue": [], "today": [], "tomorrow": [], "next_7_days": [], "later": []}
    for reminder in open_items:
        days = reminder.days_until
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


@router.put("/reminders/{reminder_id}", response_model=schemas.ReminderOut)
def update_reminder(
    reminder_id: int, data: schemas.ReminderCreate, db: Session = Depends(get_db)
):
    reminder = get_or_404(db, models.Reminder, reminder_id)
    if data.customer_id is not None:
        get_or_404(db, models.Customer, data.customer_id)
    for field, value in data.model_dump().items():
        setattr(reminder, field, value)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.post("/reminders/{reminder_id}/done", response_model=schemas.ReminderOut)
def mark_done(reminder_id: int, db: Session = Depends(get_db)):
    reminder = get_or_404(db, models.Reminder, reminder_id)
    if not reminder.done:
        reminder.done = True
        reminder.done_on = datetime.date.today()
        db.commit()
        db.refresh(reminder)
    return reminder


@router.post("/reminders/{reminder_id}/reopen", response_model=schemas.ReminderOut)
def reopen(reminder_id: int, db: Session = Depends(get_db)):
    reminder = get_or_404(db, models.Reminder, reminder_id)
    if reminder.done:
        reminder.done = False
        reminder.done_on = None
        db.commit()
        db.refresh(reminder)
    return reminder


@router.delete("/reminders/{reminder_id}", status_code=204)
def delete_reminder(reminder_id: int, db: Session = Depends(get_db)):
    reminder = get_or_404(db, models.Reminder, reminder_id)
    db.delete(reminder)
    db.commit()