# Tables
import datetime
from sqlalchemy import Column, Integer, String, Float, Date, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base

from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey, UniqueConstraint

class ProductGroup(Base):
    __tablename__ = "product_groups"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    archived = Column(Boolean, default=False, nullable=False)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("group_id", "name"),)

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    unit = Column(String, default="box")
    group_id = Column(Integer, ForeignKey("product_groups.id"), nullable=True)
    archived = Column(Boolean, default=False, nullable=False)

    group = relationship("ProductGroup")

    @property
    def display_name(self):
        if self.group is not None:
            return f"{self.group.name} - {self.name}"
        return self.name


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    opening_balance = Column(Float, nullable=False, default=0.0)
    opening_date = Column(Date, nullable=True)


class Purchase(Base):
    __tablename__ = "purchases"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    quantity = Column(Float, nullable=False)
    unit_cost = Column(Float, nullable=False)
    is_opening = Column(Boolean, nullable=False, default=False)

    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)

    product = relationship("Product")
    supplier = relationship("Supplier")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False)

    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)

    product = relationship("Product")
    customer = relationship("Customer")

class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    category = Column(String, nullable=False, index=True)
    description = Column(String, default="")
    amount = Column(Float, nullable=False)

class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    amount = Column(Float, nullable=False)
    note = Column(String, default="")

    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    customer = relationship("Customer")

class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    due_date = Column(Date, nullable=False, index=True)
    text = Column(String, nullable=False)
    kind = Column(String, nullable=False, default="note")  # "note" or "payment"
    amount = Column(Float, nullable=True)  # expected payment, for kind="payment"
    done = Column(Boolean, nullable=False, default=False)
    done_on = Column(Date, nullable=True)
    created_on = Column(Date, nullable=False, default=datetime.date.today)

    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    customer = relationship("Customer")

    @property
    def days_until(self):
        return (self.due_date - datetime.date.today()).days

    @property
    def status(self):
        if self.done:
            return "done"
        days = self.days_until
        if days < 0:
            return "overdue"
        if days == 0:
            return "today"
        if days == 1:
            return "tomorrow"
        return "upcoming"