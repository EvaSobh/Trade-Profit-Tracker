"""Admin tasks for the database.

    python manage.py info                         which database is active, and what is in it
    python manage.py create-tables [--yes]        create the tables in an empty database
    python manage.py add-missing-tables [--yes]   add tables that are new in the code
                                                  (never changes existing ones)
    python manage.py backup [--excel]             save all the data to a file in backups/
    python manage.py restore FILE [--yes]         load a backup into an EMPTY database

To run a task against the real database, set DB_TARGET for that one command only:
    $env:DB_TARGET="real"; python manage.py info; Remove-Item Env:DB_TARGET
"""
import argparse
import datetime
import os
import sys
from pathlib import Path

from sqlalchemy import func, inspect, select

from app import backup, config
from app.database import Base, engine

from app import backup, config, importer
from app.database import Base, SessionLocal, engine

def label() -> str:
    return "REAL" if config.IS_REAL_DATABASE else config.DB_TARGET


def where() -> str:
    url = engine.url
    if url.drivername.startswith("sqlite"):
        return f"file {url.database}"
    return f"{url.host}/{url.database}"


def show_banner():
    print(f"Database : {label()}  ({where()})")
    if os.getenv("DATABASE_URL"):
        print("Note     : DATABASE_URL is set in this window and overrides DB_TARGET")


def table_counts() -> dict:
    """Rows in each table, or None for a table that does not exist yet."""
    inspector = inspect(engine)
    counts = {}
    with engine.connect() as connection:
        for table in Base.metadata.sorted_tables:
            if inspector.has_table(table.name):
                counts[table.name] = connection.execute(
                    select(func.count()).select_from(table)
                ).scalar()
            else:
                counts[table.name] = None
    return counts


def command_info(args):
    show_banner()
    for name, count in table_counts().items():
        print(f"  {name:<16} {'(missing)' if count is None else count}")


def command_create_tables(args):
    show_banner()
    existing = [name for name, count in table_counts().items() if count is not None]
    if existing:
        sys.exit("Some tables already exist (" + ", ".join(existing) + "). Nothing was changed.")
    if config.IS_REAL_DATABASE and not args.yes:
        sys.exit("This would create the tables in the REAL database. Run it again with --yes to confirm.")
    Base.metadata.create_all(bind=engine)
    print(f"Created {len(Base.metadata.sorted_tables)} empty tables.")


def command_add_missing_tables(args):
    show_banner()
    missing = [name for name, count in table_counts().items() if count is None]
    if not missing:
        print("Nothing to add: every table already exists.")
        return
    if config.IS_REAL_DATABASE and not args.yes:
        sys.exit("This would add tables to the REAL database. Run it again with --yes to confirm.")
    Base.metadata.create_all(bind=engine)  # only creates tables that are missing
    print("Added: " + ", ".join(missing))

def command_import_catalog(args):
    show_banner()
    opening_date = None
    if args.opening_date:
        try:
            opening_date = datetime.date.fromisoformat(args.opening_date)
        except ValueError:
            sys.exit("--opening-date must look like 2026-12-07")

    with SessionLocal() as db:
        plan = importer.build_plan(db, Path(args.folder), opening_date)

        print()
        for line in importer.summary_lines(plan):
            print("  " + line)
        for warning in plan.warnings:
            print("  WARNING:", warning)
        for error in plan.errors:
            print("  PROBLEM:", error)
        print()

        if plan.errors:
            sys.exit("Fix the problems above and run it again. Nothing was imported.")
        if not args.apply:
            print("This was only a preview. Nothing was imported. Add --apply to import.")
            return
        if config.IS_REAL_DATABASE and not args.yes:
            sys.exit("This would import into the REAL database. Run it again with --yes to confirm.")

        counts = importer.apply_plan(db, plan, opening_date)
    print("Imported: " + ", ".join(f"{count} {name.replace('_', ' ')}" for name, count in counts.items()))

def command_backup(args):
    show_banner()
    tables = backup.export_all(engine)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    name = f"backup_{label().lower()}_{stamp}"

    json_path = backup.write_json(tables, config.BACKUP_DIR / f"{name}.json", label().lower())
    print(f"Saved {sum(len(rows) for rows in tables.values())} rows to {json_path}")
    if args.excel:
        excel_path = backup.write_excel(tables, config.BACKUP_DIR / f"{name}.xlsx")
        print(f"Saved a readable Excel copy to {excel_path}")
    print("Copy the file(s) somewhere safe, such as a USB drive.")
    print("They contain private business data: never upload them to GitHub.")


def command_restore(args):
    show_banner()
    try:
        tables = backup.read_json(Path(args.file))
    except (OSError, ValueError) as error:
        sys.exit(f"Cannot read the backup: {error}")
    if config.IS_REAL_DATABASE and not args.yes:
        sys.exit("This would load data into the REAL database. Run it again with --yes to confirm.")
    try:
        counts = backup.restore_all(engine, tables)
    except RuntimeError as error:
        sys.exit(str(error))
    print(f"Restored {sum(counts.values())} rows:")
    for name, count in counts.items():
        print(f"  {name:<16} {count}")


def main():
    parser = argparse.ArgumentParser(description="Database admin tasks.")
    commands = parser.add_subparsers(dest="command", required=True)

    info = commands.add_parser("info", help="show which database is active and what is in it")
    info.set_defaults(run=command_info)

    create = commands.add_parser("create-tables", help="create the tables in an empty database")
    create.add_argument("--yes", action="store_true", help="confirm (needed for the real database)")
    create.set_defaults(run=command_create_tables)

    add = commands.add_parser(
        "add-missing-tables", help="add tables that are new in the code (never changes existing ones)"
    )
    add.add_argument("--yes", action="store_true", help="confirm (needed for the real database)")
    add.set_defaults(run=command_add_missing_tables)

    imp = commands.add_parser(
        "import-catalog",
        help="import items, suppliers and shops (with opening stock and debts) from CSV files",
    )
    imp.add_argument("--folder", required=True, help="folder with products.csv, suppliers.csv, customers.csv")
    imp.add_argument("--opening-date", help="the day the opening stock and debts were counted, like 2026-12-07")
    imp.add_argument("--apply", action="store_true", help="really import (without it you only get a preview)")
    imp.add_argument("--yes", action="store_true", help="confirm (needed for the real database)")
    imp.set_defaults(run=command_import_catalog)

    save = commands.add_parser("backup", help="save all the data to a file")
    save.add_argument("--excel", action="store_true", help="also write a readable Excel copy")
    save.set_defaults(run=command_backup)

    load = commands.add_parser("restore", help="load a backup into an empty database")
    load.add_argument("file", help="the backup file (.json)")
    load.add_argument("--yes", action="store_true", help="confirm (needed for the real database)")
    load.set_defaults(run=command_restore)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()