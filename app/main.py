# API routes

from fastapi import FastAPI

from app.database import engine, Base
from app import models
from app.routers import catalog

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Trade & Profit Tracker")
app.include_router(catalog.router)


@app.get("/")
def root():
    return {"status": "ok"}