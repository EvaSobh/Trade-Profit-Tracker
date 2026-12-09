import csv
import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app import models

PRODUCT_COLUMNS = {"group", "item", "unit", "opening_quantity", "opening_cost"}
CUSTOMER_COLUMNS = {"name", "opening_balance"}


@dataclass
class ImportPlan:
    groups: list = field(default_factory=list)     # names of groups to create
    items: list = field(default_factory=list)      # dicts: group, name, unit, quantity, cost
    suppliers: list = field(default_factory=list)  # names
    customers: list = field(default_factory=list)  # dicts: name, balance
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def _clean(value) -> str:
    """Trim the text and squeeze repeated spaces."""
    return " ".join((value or "").split())


def _read_rows(path: Path, required: set, allowed: set, errors: list):
    """Read a CSV file into (line number, {column: text}) pairs."""
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        header = {(name or "").strip().lower() for name in (reader.fieldnames or [])}
        missing = required - header
        unknown = header - allowed
        if missing:
            errors.append(f"{path.name}: missing column(s): {', '.join(sorted(missing))}")
        if unknown:
            errors.append(f"{path.name}: unknown column(s): {', '.join(sorted(unknown))}")
        if missing or unknown:
            return []

        for row in reader:
            cleaned = {
                key.strip().lower(): (value or "").strip()
                for key, value in row.items()
                if key is not None
            }
            if not any(cleaned.values()):
                continue  # a blank line
            rows.append((reader.line_num, cleaned))
    return rows


def _number(text: str, column: str, where: str, errors: list) -> Optional[float]:
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        errors.append(f"{where}: '{text}' is not a number (column {column}; use a dot, like 12.5)")
        return None


def build_plan(db: Session, folder: Path, opening_date: Optional[datetime.date]) -> ImportPlan:
    """Read the files, check everything, and say what would be created. Changes nothing."""
    plan = ImportPlan()
    needs_date = False

    group_names = {g.id: g.name.casefold() for g in db.query(models.ProductGroup).all()}
    existing_groups = set(group_names.values())
    existing_items = {
        (group_names.get(p.group_id, ""), p.name.casefold()) for p in db.query(models.Product).all()
    }
    existing_suppliers = {s.name.casefold() for s in db.query(models.Supplier).all()}
    existing_customers = {c.name.casefold() for c in db.query(models.Customer).all()}

    products_file = folder / "products.csv"
    suppliers_file = folder / "suppliers.csv"
    customers_file = folder / "customers.csv"
    if not any(path.exists() for path in (products_file, suppliers_file, customers_file)):
        plan.errors.append(
            f"No files found in '{folder}'. Expected products.csv, suppliers.csv or customers.csv."
        )
        return plan

    if products_file.exists():
        seen = set()
        new_groups = {}
        for line, row in _read_rows(products_file, {"item"}, PRODUCT_COLUMNS, plan.errors):
            where = f"products.csv line {line}"
            item = _clean(row.get("item"))
            group = _clean(row.get("group"))
            unit = _clean(row.get("unit")) or "box"
            if not item:
                plan.errors.append(f"{where}: the item name is empty")
                continue

            label = f"{group} - {item}" if group else item
            key = (group.casefold(), item.casefold())
            if key in seen:
                plan.errors.append(f"{where}: '{label}' appears twice in the file")
                continue
            seen.add(key)
            if key in existing_items:
                plan.warnings.append(f"{where}: '{label}' already exists, so it was skipped")
                continue

            quantity_text = row.get("opening_quantity", "")
            quantity = _number(quantity_text, "opening_quantity", where, plan.errors)
            bad_quantity = quantity_text != "" and quantity is None
            if quantity is not None and quantity < 0:
                plan.errors.append(f"{where}: opening_quantity cannot be negative")
                quantity = None
                bad_quantity = True
            cost = _number(row.get("opening_cost", ""), "opening_cost", where, plan.errors)
            if cost is not None and cost < 0:
                plan.errors.append(f"{where}: opening_cost cannot be negative")
                cost = None

            if quantity:
                needs_date = True
                if cost is None or cost <= 0:
                    plan.errors.append(f"{where}: '{label}' has opening stock, so it needs an opening_cost above 0")
            elif cost and not bad_quantity:
                plan.warnings.append(f"{where}: opening_cost is ignored because there is no opening_quantity")

            if group and group.casefold() not in existing_groups and group.casefold() not in new_groups:
                new_groups[group.casefold()] = group
            plan.items.append(
                {"group": group, "name": item, "unit": unit, "quantity": quantity or 0.0, "cost": cost}
            )
        plan.groups = list(new_groups.values())

    if suppliers_file.exists():
        seen = set()
        for line, row in _read_rows(suppliers_file, {"name"}, {"name"}, plan.errors):
            where = f"suppliers.csv line {line}"
            name = _clean(row.get("name"))
            if not name:
                plan.errors.append(f"{where}: the name is empty")
            elif name.casefold() in seen:
                plan.errors.append(f"{where}: '{name}' appears twice in the file")
            elif name.casefold() in existing_suppliers:
                plan.warnings.append(f"{where}: '{name}' already exists, so it was skipped")
            else:
                plan.suppliers.append(name)
            seen.add(name.casefold())

    if customers_file.exists():
        seen = set()
        for line, row in _read_rows(customers_file, {"name"}, CUSTOMER_COLUMNS, plan.errors):
            where = f"customers.csv line {line}"
            name = _clean(row.get("name"))
            if not name:
                plan.errors.append(f"{where}: the name is empty")
                continue
            if name.casefold() in seen:
                plan.errors.append(f"{where}: '{name}' appears twice in the file")
                continue
            seen.add(name.casefold())
            if name.casefold() in existing_customers:
                plan.warnings.append(f"{where}: '{name}' already exists, so it was skipped")
                continue
            balance = _number(row.get("opening_balance", ""), "opening_balance", where, plan.errors)
            if balance:
                needs_date = True
            plan.customers.append({"name": name, "balance": balance or 0.0})

    if needs_date and opening_date is None:
        plan.errors.append(
            "There is opening stock or an opening debt, so an opening date is needed "
            "(for example --opening-date 2026-12-07)."
        )
    return plan


def summary_lines(plan: ImportPlan) -> list:
    with_stock = [i for i in plan.items if i["quantity"] > 0]
    stock_value = sum(i["quantity"] * i["cost"] for i in with_stock if i["cost"])
    debts = sum(c["balance"] for c in plan.customers if c["balance"] > 0)
    credits = -sum(c["balance"] for c in plan.customers if c["balance"] < 0)
    return [
        f"Groups to create       : {len(plan.groups)}",
        f"Items to create        : {len(plan.items)}  ({len(with_stock)} with opening stock)",
        f"Suppliers to create    : {len(plan.suppliers)}",
        f"Shops to create        : {len(plan.customers)}  "
        f"({sum(1 for c in plan.customers if c['balance'])} with an opening balance)",
        f"Opening stock value    : {stock_value:.2f}",
        f"Total owed by shops    : {debts:.2f}",
        f"Total shop credits     : {credits:.2f}",
    ]


def apply_plan(db: Session, plan: ImportPlan, opening_date: Optional[datetime.date]) -> dict:
    """Create everything in the plan, all in one go (or nothing, if something fails)."""
    if plan.errors:
        raise ValueError("The plan has problems, so nothing was imported")

    try:
        groups = {g.name.casefold(): g for g in db.query(models.ProductGroup).all()}
        for name in plan.groups:
            group = models.ProductGroup(name=name)
            db.add(group)
            groups[name.casefold()] = group
        db.flush()  # gives the new groups their ids

        products = []
        for item in plan.items:
            group = groups.get(item["group"].casefold()) if item["group"] else None
            product = models.Product(
                name=item["name"], unit=item["unit"], group_id=group.id if group else None
            )
            db.add(product)
            products.append((product, item))
        db.flush()  # gives the new items their ids

        opening_rows = 0
        for product, item in products:
            if item["quantity"] > 0:
                db.add(
                    models.Purchase(
                        date=opening_date,
                        product_id=product.id,
                        supplier_id=None,
                        quantity=item["quantity"],
                        unit_cost=item["cost"],
                        is_opening=True,
                    )
                )
                opening_rows += 1

        for name in plan.suppliers:
            db.add(models.Supplier(name=name))
        for customer in plan.customers:
            balance = round(customer["balance"], 2)
            db.add(
                models.Customer(
                    name=customer["name"],
                    opening_balance=balance,
                    opening_date=opening_date if balance else None,
                )
            )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "groups": len(plan.groups),
        "items": len(plan.items),
        "opening_stock_entries": opening_rows,
        "suppliers": len(plan.suppliers),
        "customers": len(plan.customers),
    }