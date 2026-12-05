# Input/output validation
import datetime
from typing import Annotated, Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

class ProductGroupCreate(BaseModel):
    name: Name


class ProductGroupOut(ProductGroupCreate):
    id: int
    archived: bool = False
    model_config = ConfigDict(from_attributes=True)


class ProductCreate(BaseModel):
    name: Name
    unit: str = "box"
    group_id: Optional[int] = None


class ProductOut(ProductCreate):
    id: int
    display_name: str
    archived: bool = False
    model_config = ConfigDict(from_attributes=True)


class SupplierCreate(BaseModel):
    name: Name


class SupplierOut(SupplierCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class CustomerCreate(BaseModel):
    name: Name


class CustomerOut(CustomerCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)

class PurchaseCreate(BaseModel):
    date: datetime.date
    product_id: int
    supplier_id: int
    quantity: float = Field(gt=0)
    unit_cost: float = Field(gt=0)


class PurchaseOut(BaseModel):
    id: int
    date: datetime.date
    quantity: float
    unit_cost: float
    product: ProductOut
    supplier: SupplierOut
    model_config = ConfigDict(from_attributes=True)


class SaleBase(BaseModel):
    date: datetime.date
    product_id: int
    customer_id: int
    quantity: float = Field(gt=0)
    unit_price: float = Field(gt=0)


class SaleCreate(SaleBase):
    amount_paid: float = Field(default=0, ge=0)


class SaleOut(BaseModel):
    id: int
    date: datetime.date
    quantity: float
    unit_price: float
    product: ProductOut
    customer: CustomerOut
    model_config = ConfigDict(from_attributes=True)


class StockOut(BaseModel):
    product_id: int
    product_name: str
    group_id: Optional[int] = None
    bought: float
    sold: float
    in_stock: float


class GroupStockOut(BaseModel):
    group_id: Optional[int] = None
    group_name: str
    bought: float
    sold: float
    in_stock: float
    items: list[StockOut]

class ExpenseCreate(BaseModel):
    date: datetime.date
    category: str = Field(min_length=1)
    description: str = ""
    amount: float = Field(gt=0)

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        value = value.strip().capitalize()
        if not value:
            raise ValueError("category cannot be empty")
        return value


class ExpenseOut(ExpenseCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)

class PaymentCreate(BaseModel):
    date: datetime.date
    customer_id: int
    amount: float = Field(gt=0)
    note: str = ""


class PaymentOut(BaseModel):
    id: int
    date: datetime.date
    amount: float
    note: str
    customer: CustomerOut
    model_config = ConfigDict(from_attributes=True)


class CustomerBalanceOut(BaseModel):
    customer_id: int
    customer_name: str
    total_sales: float
    total_paid: float
    balance: float

class StatementLineOut(BaseModel):
    date: datetime.date
    type: str
    description: str
    debit: float
    credit: float
    balance: float


class StatementOut(BaseModel):
    customer_id: int
    customer_name: str
    date_from: Optional[datetime.date] = None
    date_to: Optional[datetime.date] = None
    opening_balance: float
    total_sales: float
    total_paid: float
    closing_balance: float
    lines: list[StatementLineOut]


class DebtOut(BaseModel):
    customer_id: int
    customer_name: str
    balance: float
    oldest_unpaid_date: datetime.date
    days_outstanding: int
    age_buckets: dict[str, float]


class DebtsOut(BaseModel):
    as_of: datetime.date
    total_owed: float
    customers: list[DebtOut]

ReminderText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class ReminderCreate(BaseModel):
    due_date: datetime.date
    text: ReminderText
    kind: Literal["note", "payment"] = "note"
    customer_id: Optional[int] = None
    amount: Optional[float] = Field(default=None, gt=0)

    @model_validator(mode="after")
    def check_kind(self):
        if self.kind == "payment" and self.customer_id is None:
            raise ValueError("A payment reminder needs a shop (customer_id)")
        if self.kind == "note" and self.amount is not None:
            raise ValueError("Only payment reminders can have an amount")
        return self


class ReminderOut(BaseModel):
    id: int
    due_date: datetime.date
    text: str
    kind: str
    amount: Optional[float] = None
    done: bool
    done_on: Optional[datetime.date] = None
    created_on: datetime.date
    status: str
    days_until: int
    customer: Optional[CustomerOut] = None
    model_config = ConfigDict(from_attributes=True)


class AgendaOut(BaseModel):
    overdue: list[ReminderOut]
    today: list[ReminderOut]
    tomorrow: list[ReminderOut]
    next_7_days: list[ReminderOut]
    later: list[ReminderOut]
    counts: dict[str, int]