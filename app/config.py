import os

from dotenv import load_dotenv

load_dotenv()  # reads the .env file, if there is one

COMPANY_NAME = os.getenv("COMPANY_NAME", "Demo Trading Company")
CURRENCY_SYMBOL = os.getenv("CURRENCY_SYMBOL", "$")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./trade_tracker.db")

DEFAULT_EXPENSE_CATEGORIES = [
    "Gas",
    "Vehicle maintenance",
    "Rent",
    "Salaries",
    "Electricity",
    "Other",
]

LOW_STOCK_DAYS = 7          # warn when stock lasts fewer than this many days
LOW_STOCK_WINDOW_DAYS = 30  # how far back to look when measuring sales speed