import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db

router = APIRouter()


def get_or_404(db: Session, model, item_id: int):
    """Return the row with this id, or raise a 404 error."""
    obj = db.get(model, item_id)
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{model.__name__} {item_id} not found")
    return obj


def quantity_totals(db: Session, product_id: int):
    """Return (total bought, total sold) for one product."""
    bought = (
        db.query(func.coalesce(func.sum(models.Purchase.quantity), 0))
        .filter(models.Purchase.product_id == product_id)
        .scalar()
    )
    sold = (
        db.query(func.coalesce(func.sum(models.Sale.quantity), 0))
        .filter(models.Sale.product_id == product_id)
        .scalar()
    )
    return bought, sold

def check_stock_history(db: Session, product_id: int):
    """Replay all purchases and sales of a product in date order.
    Raise ValueError if the stock would ever go below zero."""
    purchases = (
        db.query(models.Purchase).filter(models.Purchase.product_id == product_id).all()
    )
    sales = db.query(models.Sale).filter(models.Sale.product_id == product_id).all()

    # (date, order, change). On the same date, purchases (0) come before sales (1).
    events = [(p.date, 0, p.quantity) for p in purchases]
    events += [(s.date, 1, -s.quantity) for s in sales]
    events.sort(key=lambda e: (e[0], e[1]))

    stock = 0.0
    for event_date, _, change in events:
        stock += change
        if stock < -1e-9:
            raise ValueError(f"Stock would go negative on {event_date}")


def save_or_rollback(db: Session, product_ids):
    """Apply pending changes, check the stock history of each affected
    product, and undo everything if the history would become invalid."""
    try:
        db.flush()
        for product_id in set(product_ids):
            check_stock_history(db, product_id)
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))
    db.commit()

@router.post("/purchases", response_model=schemas.PurchaseOut, status_code=201)
def create_purchase(data: schemas.PurchaseCreate, db: Session = Depends(get_db)):
    get_or_404(db, models.Product, data.product_id)
    get_or_404(db, models.Supplier, data.supplier_id)

    purchase = models.Purchase(**data.model_dump())
    db.add(purchase)
    db.commit()
    db.refresh(purchase)
    return purchase


@router.get("/purchases", response_model=list[schemas.PurchaseOut])
def list_purchases(
    supplier_id: Optional[int] = None,
    product_id: Optional[int] = None,
    date_from: Optional[datetime.date] = None,
    date_to: Optional[datetime.date] = None,
    db: Session = Depends(get_db),
):
    query = db.query(models.Purchase)
    if supplier_id is not None:
        query = query.filter(models.Purchase.supplier_id == supplier_id)
    if product_id is not None:
        query = query.filter(models.Purchase.product_id == product_id)
    if date_from is not None:
        query = query.filter(models.Purchase.date >= date_from)
    if date_to is not None:
        query = query.filter(models.Purchase.date <= date_to)
    return query.order_by(models.Purchase.date.desc(), models.Purchase.id.desc()).all()


@router.post("/sales", response_model=schemas.SaleOut, status_code=201)
def create_sale(data: schemas.SaleCreate, db: Session = Depends(get_db)):
    get_or_404(db, models.Product, data.product_id)
    get_or_404(db, models.Customer, data.customer_id)

    sale = models.Sale(**data.model_dump())
    db.add(sale)
    save_or_rollback(db, [data.product_id])
    db.refresh(sale)
    return sale


@router.get("/sales", response_model=list[schemas.SaleOut])
def list_sales(
    customer_id: Optional[int] = None,
    product_id: Optional[int] = None,
    date_from: Optional[datetime.date] = None,
    date_to: Optional[datetime.date] = None,
    db: Session = Depends(get_db),
):
    query = db.query(models.Sale)
    if customer_id is not None:
        query = query.filter(models.Sale.customer_id == customer_id)
    if product_id is not None:
        query = query.filter(models.Sale.product_id == product_id)
    if date_from is not None:
        query = query.filter(models.Sale.date >= date_from)
    if date_to is not None:
        query = query.filter(models.Sale.date <= date_to)
    return query.order_by(models.Sale.date.desc(), models.Sale.id.desc()).all()


@router.get("/stock", response_model=list[schemas.StockOut])
def get_stock(db: Session = Depends(get_db)):
    products = db.query(models.Product).order_by(models.Product.name).all()
    result = []
    for product in products:
        bought, sold = quantity_totals(db, product.id)
        result.append(
            schemas.StockOut(
                product_id=product.id,
                product_name=product.name,
                bought=bought,
                sold=sold,
                in_stock=bought - sold,
            )
        )
    return result

@router.put("/purchases/{purchase_id}", response_model=schemas.PurchaseOut)
def update_purchase(
    purchase_id: int, data: schemas.PurchaseCreate, db: Session = Depends(get_db)
):
    purchase = get_or_404(db, models.Purchase, purchase_id)
    get_or_404(db, models.Product, data.product_id)
    get_or_404(db, models.Supplier, data.supplier_id)

    old_product_id = purchase.product_id
    for field, value in data.model_dump().items():
        setattr(purchase, field, value)

    save_or_rollback(db, [old_product_id, data.product_id])
    db.refresh(purchase)
    return purchase


@router.delete("/purchases/{purchase_id}", status_code=204)
def delete_purchase(purchase_id: int, db: Session = Depends(get_db)):
    purchase = get_or_404(db, models.Purchase, purchase_id)
    product_id = purchase.product_id
    db.delete(purchase)
    save_or_rollback(db, [product_id])


@router.put("/sales/{sale_id}", response_model=schemas.SaleOut)
def update_sale(sale_id: int, data: schemas.SaleCreate, db: Session = Depends(get_db)):
    sale = get_or_404(db, models.Sale, sale_id)
    get_or_404(db, models.Product, data.product_id)
    get_or_404(db, models.Customer, data.customer_id)

    old_product_id = sale.product_id
    for field, value in data.model_dump().items():
        setattr(sale, field, value)

    save_or_rollback(db, [old_product_id, data.product_id])
    db.refresh(sale)
    return sale


@router.delete("/sales/{sale_id}", status_code=204)
def delete_sale(sale_id: int, db: Session = Depends(get_db)):
    sale = get_or_404(db, models.Sale, sale_id)
    product_id = sale.product_id
    db.delete(sale)
    save_or_rollback(db, [product_id])