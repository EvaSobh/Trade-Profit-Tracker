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