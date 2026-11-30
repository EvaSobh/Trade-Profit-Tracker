# API routes

from fastapi import FastAPI

from app.database import engine, Base
from app import models
from app.routers import catalog, transactions

from app.routers import catalog, transactions, reporting

from app.routers import catalog, transactions, reporting, expenses

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Trade & Profit Tracker")
app.include_router(catalog.router)
app.include_router(transactions.router)

app.include_router(reporting.router)

app.include_router(expenses.router)

@app.get("/")
def root():
    return {"status": "ok"}