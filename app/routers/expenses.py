import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import analytics, config, models, schemas
from app.database import get_db
from app.routers.transactions import get_or_404

router = APIRouter(tags=["expenses"])


@router.post("/expenses", response_model=schemas.ExpenseOut, status_code=201)
def create_expense(data: schemas.ExpenseCreate, db: Session = Depends(get_db)):
    expense = models.Expense(**data.model_dump())
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


@router.get("/expenses", response_model=list[schemas.ExpenseOut])
def list_expenses(
    category: Optional[str] = None,
    date_from: Optional[datetime.date] = None,
    date_to: Optional[datetime.date] = None,
    db: Session = Depends(get_db),
):
    query = db.query(models.Expense)
    if category is not None:
        query = query.filter(models.Expense.category == category.strip().capitalize())
    if date_from is not None:
        query = query.filter(models.Expense.date >= date_from)
    if date_to is not None:
        query = query.filter(models.Expense.date <= date_to)
    return query.order_by(models.Expense.date.desc(), models.Expense.id.desc()).all()


@router.put("/expenses/{expense_id}", response_model=schemas.ExpenseOut)
def update_expense(
    expense_id: int, data: schemas.ExpenseCreate, db: Session = Depends(get_db)
):
    expense = get_or_404(db, models.Expense, expense_id)
    for field, value in data.model_dump().items():
        setattr(expense, field, value)
    db.commit()
    db.refresh(expense)
    return expense


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    expense = get_or_404(db, models.Expense, expense_id)
    db.delete(expense)
    db.commit()

@router.get("/expenses/categories")
def list_expense_categories(db: Session = Depends(get_db)):
    expenses = db.query(models.Expense).all()
    return analytics.expense_categories(expenses, config.DEFAULT_EXPENSE_CATEGORIES)