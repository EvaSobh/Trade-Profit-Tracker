import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import accounts, models, schemas
from app.database import get_db
from app.routers.transactions import get_or_404

router = APIRouter(tags=["payments"])


@router.post("/payments", response_model=schemas.PaymentOut, status_code=201)
def create_payment(data: schemas.PaymentCreate, db: Session = Depends(get_db)):
    get_or_404(db, models.Customer, data.customer_id)
    payment = models.Payment(**data.model_dump())
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/payments", response_model=list[schemas.PaymentOut])
def list_payments(
    customer_id: Optional[int] = None,
    date_from: Optional[datetime.date] = None,
    date_to: Optional[datetime.date] = None,
    db: Session = Depends(get_db),
):
    query = db.query(models.Payment)
    if customer_id is not None:
        query = query.filter(models.Payment.customer_id == customer_id)
    if date_from is not None:
        query = query.filter(models.Payment.date >= date_from)
    if date_to is not None:
        query = query.filter(models.Payment.date <= date_to)
    return query.order_by(models.Payment.date.desc(), models.Payment.id.desc()).all()


@router.put("/payments/{payment_id}", response_model=schemas.PaymentOut)
def update_payment(
    payment_id: int, data: schemas.PaymentCreate, db: Session = Depends(get_db)
):
    payment = get_or_404(db, models.Payment, payment_id)
    get_or_404(db, models.Customer, data.customer_id)
    for field, value in data.model_dump().items():
        setattr(payment, field, value)
    db.commit()
    db.refresh(payment)
    return payment


@router.delete("/payments/{payment_id}", status_code=204)
def delete_payment(payment_id: int, db: Session = Depends(get_db)):
    payment = get_or_404(db, models.Payment, payment_id)
    db.delete(payment)
    db.commit()


@router.get("/customers/balances", response_model=list[schemas.CustomerBalanceOut])
def get_customer_balances(db: Session = Depends(get_db)):
    return accounts.customer_balances(db)