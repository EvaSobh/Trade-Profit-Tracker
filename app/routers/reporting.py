from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.reports import monthly_report, profit_breakdown

from app.reports import monthly_report, profit_breakdown, expenses_by_category

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/monthly")
def get_monthly_report(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    return monthly_report(db, year, month)


@router.get("/by-product")
def get_profit_by_product(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    return profit_breakdown(db, year, month, "product")


@router.get("/by-customer")
def get_profit_by_customer(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    return profit_breakdown(db, year, month, "customer")

@router.get("/expenses")
def get_expenses_by_category(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    return expenses_by_category(db, year, month)

@router.get("/by-group")
def get_profit_by_group(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    return profit_breakdown(db, year, month, "group")