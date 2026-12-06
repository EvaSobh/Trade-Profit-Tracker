import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # reads the .env file, if there is one

BASE_DIR = Path(__file__).resolve().parent.parent  # the finance-tracker folder

COMPANY_NAME = os.getenv("COMPANY_NAME", "Demo Trading Company")
CURRENCY_SYMBOL = os.getenv("CURRENCY_SYMBOL", "$")

# Which database the app uses: "local" (a file on this computer),
# "demo" or "real" (both on Neon)
DB_TARGET = os.getenv("DB_TARGET", "local").lower()


def _postgres_url(url: str) -> str:
    """Neon gives 'postgresql://...'. SQLAlchemy must be told to use the psycopg driver."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _database_url() -> str:
    explicit = os.getenv("DATABASE_URL")  # the tests set this, and it wins over everything
    if explicit:
        return explicit

    if DB_TARGET in ("demo", "real"):
        variable = f"NEON_{DB_TARGET.upper()}_URL"
        url = os.getenv(variable)
        if not url:
            raise RuntimeError(
                f"DB_TARGET is '{DB_TARGET}' but {variable} is missing from your .env file"
            )
        return _postgres_url(url)

    return f"sqlite:///{(BASE_DIR / 'trade_tracker.db').as_posix()}"


DATABASE_URL = _database_url()

BACKUP_DIR = BASE_DIR / "backups"

_real_url = os.getenv("NEON_REAL_URL")
# True whenever the app points at the real database, however that came about
IS_REAL_DATABASE = DB_TARGET == "real" or bool(
    _real_url and DATABASE_URL == _postgres_url(_real_url)
)

LOW_STOCK_DAYS = 7          # warn when stock lasts fewer than this many days
LOW_STOCK_WINDOW_DAYS = 30  # how far back to look when measuring sales speed

DEFAULT_EXPENSE_CATEGORIES = [
    "Gas",
    "Vehicle maintenance",
    "Rent",
    "Salaries",
    "Electricity",
    "Other",
]