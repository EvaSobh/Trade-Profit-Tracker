# API routes

from fastapi import FastAPI

from app.database import engine, Base
from app import models

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Trade & Profit Tracker")


@app.get("/")
def root():
    return {"status": "ok"}