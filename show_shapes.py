import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import api

CALLS = [
    ("/reports/suppliers", {"date_from": "2026-01-01", "date_to": "2026-12-31"}),
    ("/reports/supplier-prices", {}),
    ("/reports/expense-summary", {"date_from": "2026-01-01", "date_to": "2026-12-31"}),
    ("/reports/expense-detail", {"date_from": "2026-01-01", "date_to": "2026-12-31"}),
    ("/expenses/categories", {}),
]
for path, params in CALLS:
    print("=" * 70, "\n", path, params)
    try:
        text = json.dumps(api.get(path, **params), ensure_ascii=False, default=str, indent=1)
        print(text[:1800] + ("\n... (cut)" if len(text) > 1800 else ""))
    except Exception as exc:
        print("ERROR:", getattr(exc, "message", exc))
