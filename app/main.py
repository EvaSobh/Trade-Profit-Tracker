import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import config
from app.database import engine, Base
from app import models

from app.routers import catalog, transactions, reporting, expenses, payments, reminders, home

logger = logging.getLogger("trade_tracker")

if not config.IS_REAL_DATABASE:
    Base.metadata.create_all(bind=engine)

app = FastAPI(title=config.COMPANY_NAME)
app.include_router(catalog.router)
app.include_router(transactions.router)
app.include_router(reporting.router)
app.include_router(expenses.router)
app.include_router(payments.router)
app.include_router(reminders.router)
app.include_router(home.router)

@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/")
def root():
    return {"status": "ok"}


@app.get("/settings")
def get_settings():
    return {
        "company_name": config.COMPANY_NAME,
        "currency_symbol": config.CURRENCY_SYMBOL,
        "database": "real" if config.IS_REAL_DATABASE else config.DB_TARGET,
    }