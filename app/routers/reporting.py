from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.reports import monthly_report, profit_breakdown

from app.reports import monthly_report, profit_breakdown, expenses_by_category

import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import analytics
from app.database import get_db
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

def check_range(date_from: datetime.date, date_to: datetime.date):
    if date_from > date_to:
        raise HTTPException(status_code=400, detail="date_from must not be after date_to")
    if date_from.year < 2000 or date_to.year > 2100:
        raise HTTPException(status_code=400, detail="Dates must be between 2000 and 2100")


@router.get("/summary")
def get_summary(
    date_from: datetime.date,
    date_to: datetime.date,
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.compare_periods(data, date_from, date_to)


@router.get("/yearly")
def get_yearly(year: int = Query(ge=2001, le=2100), db: Session = Depends(get_db)):
    data = analytics.load_report_data(db)
    return analytics.yearly_report(data, year)


@router.get("/top-products")
def get_top_products(
    date_from: datetime.date,
    date_to: datetime.date,
    sort_by: Literal["profit", "units", "revenue"] = "profit",
    level: Literal["item", "group"] = "item",
    order: Literal["best", "worst"] = "best",
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.ranking(
        data, date_from, date_to, "product", sort_by, level, order, limit
    )


@router.get("/top-customers")
def get_top_customers(
    date_from: datetime.date,
    date_to: datetime.date,
    sort_by: Literal["profit", "revenue"] = "profit",
    order: Literal["best", "worst"] = "best",
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.ranking(
        data, date_from, date_to, "customer", sort_by, "item", order, limit
    )

@router.get("/suppliers")
def get_supplier_report(
    date_from: datetime.date,
    date_to: datetime.date,
    level: Literal["item", "group"] = "item",
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.supplier_report(data, date_from, date_to, level)


@router.get("/supplier-prices")
def get_supplier_prices(
    date_from: datetime.date,
    date_to: datetime.date,
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.price_comparison(data, date_from, date_to)

@router.get("/expense-summary")
def get_expense_summary(
    date_from: datetime.date,
    date_to: datetime.date,
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.expense_summary(data, date_from, date_to)


@router.get("/expense-detail")
def get_expense_detail(
    date_from: datetime.date,
    date_to: datetime.date,
    category: str = Query(min_length=1),
    db: Session = Depends(get_db),
):
    check_range(date_from, date_to)
    data = analytics.load_report_data(db)
    return analytics.expense_detail(data, category, date_from, date_to)