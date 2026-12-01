from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.routers.transactions import get_or_404

router = APIRouter()


def create_named(db: Session, model, data):
    """Create a row for any table that has a unique 'name' column."""
    wanted = data.name.casefold()
    if any(row.name.casefold() == wanted for row in db.query(model).all()):
        raise HTTPException(
            status_code=400,
            detail=f"{model.__name__} '{data.name}' already exists",
        )
    obj = model(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def ensure_item_name_free(db: Session, name: str, group_id, exclude_id=None):
    """Raise an error if this group already has an item with this name."""
    query = db.query(models.Product)
    if group_id is None:
        query = query.filter(models.Product.group_id.is_(None))
    else:
        query = query.filter(models.Product.group_id == group_id)

    wanted = name.casefold()
    for row in query.all():
        if row.id != exclude_id and row.name.casefold() == wanted:
            raise HTTPException(
                status_code=400, detail=f"'{name}' already exists in this group"
            )


# ---------- Product groups ----------


@router.post("/product-groups", response_model=schemas.ProductGroupOut, status_code=201)
def create_group(group: schemas.ProductGroupCreate, db: Session = Depends(get_db)):
    return create_named(db, models.ProductGroup, group)


@router.get("/product-groups", response_model=list[schemas.ProductGroupOut])
def list_groups(db: Session = Depends(get_db)):
    return db.query(models.ProductGroup).order_by(models.ProductGroup.name).all()


@router.put("/product-groups/{group_id}", response_model=schemas.ProductGroupOut)
def rename_group(
    group_id: int, data: schemas.ProductGroupCreate, db: Session = Depends(get_db)
):
    group = get_or_404(db, models.ProductGroup, group_id)
    wanted = data.name.casefold()
    others = db.query(models.ProductGroup).filter(models.ProductGroup.id != group_id)
    if any(g.name.casefold() == wanted for g in others.all()):
        raise HTTPException(status_code=400, detail=f"Group '{data.name}' already exists")
    group.name = data.name
    db.commit()
    db.refresh(group)
    return group


@router.delete("/product-groups/{group_id}", status_code=204)
def delete_group(group_id: int, db: Session = Depends(get_db)):
    group = get_or_404(db, models.ProductGroup, group_id)
    has_items = (
        db.query(models.Product).filter(models.Product.group_id == group_id).count()
    )
    if has_items:
        raise HTTPException(
            status_code=400,
            detail="This group still has items. Move them to another group first.",
        )
    db.delete(group)
    db.commit()


# ---------- Products (items) ----------


@router.post("/products", response_model=schemas.ProductOut, status_code=201)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    if product.group_id is not None:
        get_or_404(db, models.ProductGroup, product.group_id)
    ensure_item_name_free(db, product.name, product.group_id)

    obj = models.Product(**product.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/products", response_model=list[schemas.ProductOut])
def list_products(group_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(models.Product)
    if group_id is not None:
        query = query.filter(models.Product.group_id == group_id)
    return sorted(query.all(), key=lambda p: p.display_name.casefold())


@router.put("/products/{product_id}", response_model=schemas.ProductOut)
def update_product(
    product_id: int, data: schemas.ProductCreate, db: Session = Depends(get_db)
):
    product = get_or_404(db, models.Product, product_id)
    if data.group_id is not None:
        get_or_404(db, models.ProductGroup, data.group_id)
    ensure_item_name_free(db, data.name, data.group_id, exclude_id=product_id)

    for field, value in data.model_dump().items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


# ---------- Suppliers and customers ----------


@router.post("/suppliers", response_model=schemas.SupplierOut, status_code=201)
def create_supplier(supplier: schemas.SupplierCreate, db: Session = Depends(get_db)):
    return create_named(db, models.Supplier, supplier)


@router.get("/suppliers", response_model=list[schemas.SupplierOut])
def list_suppliers(db: Session = Depends(get_db)):
    return db.query(models.Supplier).order_by(models.Supplier.name).all()


@router.post("/customers", response_model=schemas.CustomerOut, status_code=201)
def create_customer(customer: schemas.CustomerCreate, db: Session = Depends(get_db)):
    return create_named(db, models.Customer, customer)


@router.get("/customers", response_model=list[schemas.CustomerOut])
def list_customers(db: Session = Depends(get_db)):
    return db.query(models.Customer).order_by(models.Customer.name).all()