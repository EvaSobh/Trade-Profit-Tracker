import datetime
import json
from pathlib import Path

from sqlalchemy import func, inspect, select, text
from sqlalchemy.engine import Engine

from app import models  # noqa: F401  (this registers every table)
from app.database import Base

FORMAT = "trade-tracker-backup"
VERSION = 1


def export_all(engine: Engine) -> dict:
    """Read every table into plain Python data."""
    tables = {}
    with engine.connect() as connection:
        for table in Base.metadata.sorted_tables:
            query = select(table).order_by(*table.primary_key.columns)
            rows = connection.execute(query).mappings().all()
            tables[table.name] = [dict(row) for row in rows]
    return tables


def _json_default(value):
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    raise TypeError(f"Cannot save a {type(value).__name__} to a backup file")


def write_json(tables: dict, path: Path, database_name: str) -> Path:
    document = {
        "format": FORMAT,
        "version": VERSION,
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "database": database_name,
        "tables": tables,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(document, indent=1, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )
    return path


def read_json(path: Path) -> dict:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        raise ValueError("this file is not a Trade Tracker backup")
    return document["tables"]


def write_excel(tables: dict, path: Path) -> Path:
    """A readable copy: one sheet per table. (Use the JSON file to restore.)"""
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows in tables.items():
        sheet = workbook.create_sheet(title=name[:31])
        columns = [column.name for column in Base.metadata.tables[name].columns]
        sheet.append(columns)
        for row in rows:
            sheet.append([row[column] for column in columns])
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path


def _convert_value(column, value):
    """JSON stores dates as text; turn them back into dates."""
    if value is None:
        return None
    try:
        python_type = column.type.python_type
    except NotImplementedError:
        return value
    if python_type is datetime.date and isinstance(value, str):
        return datetime.date.fromisoformat(value)
    return value


def restore_all(engine: Engine, tables: dict) -> dict:
    """Load a backup into an EMPTY database. Everything is saved, or nothing is."""
    inspector = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            raise RuntimeError(
                f"The table '{table.name}' does not exist. "
                "Run 'python manage.py create-tables' first."
            )

    counts = {}
    with engine.begin() as connection:
        for table in Base.metadata.sorted_tables:
            if connection.execute(select(func.count()).select_from(table)).scalar():
                raise RuntimeError(
                    f"The table '{table.name}' already has data. "
                    "A restore only works on an empty database."
                )

        for table in Base.metadata.sorted_tables:
            rows = tables.get(table.name, [])
            counts[table.name] = len(rows)
            if not rows:
                continue

            known = {column.name: column for column in table.columns}
            unknown = set(rows[0]) - set(known)
            if unknown:
                raise RuntimeError(
                    f"The backup has columns that '{table.name}' does not have: "
                    + ", ".join(sorted(unknown))
                )
            prepared = [
                {name: _convert_value(known[name], value) for name, value in row.items()}
                for row in rows
            ]
            connection.execute(table.insert(), prepared)

        if engine.dialect.name == "postgresql":
            # Rows were inserted with their old ids, so move the id counters past them.
            for table in Base.metadata.sorted_tables:
                if "id" in table.c:
                    connection.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {table.name}), 0) + 1, false)"
                        )
                    )
    return counts