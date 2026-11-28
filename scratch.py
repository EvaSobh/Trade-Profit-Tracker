import json
from app.database import SessionLocal
from app.reports import monthly_report

db = SessionLocal()
print(json.dumps(monthly_report(db, 2026, 11), indent=2))
db.close()