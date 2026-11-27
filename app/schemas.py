# Input/output validation

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    name: str = Field(min_length=1)
    unit: str = "box"


class ProductOut(ProductCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class SupplierCreate(BaseModel):
    name: str = Field(min_length=1)


class SupplierOut(SupplierCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1)


class CustomerOut(CustomerCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)