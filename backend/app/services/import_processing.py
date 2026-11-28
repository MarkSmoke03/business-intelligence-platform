"""Turning validated import rows into business records.

Two steps share one code path so the preview can never disagree with the result:

    plan_rows()  -> decide, for every valid row, what would happen (create / update /
                    unchanged / skip as duplicate). Read-only: this is the "Confirm" preview.
    apply_plan() -> carry out that plan. Called inside the same transaction as the plan,
                    so the plan is based on exactly the data it will be applied to.

Rules worth knowing:
- Duplicates are matched against records already in the database (see each TargetSpec's
  `duplicate_rule`). Matching is case-insensitive for codes and SKUs.
- On update, only mapped columns are considered, and an *empty* cell never erases existing
  data: blank means "no information", not "delete".
- Records created by an import keep a reference to it (`data_import_id`) for lineage.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.data_processing.targets import TARGETS, DuplicatePolicy, TargetSpec
from app.data_processing.validation import ParsedRow
from app.models import Customer, Expense, Product
from app.models.enums import ImportTarget

Action = Literal["create", "update", "unchanged", "skip_duplicate"]
ACTIONS: tuple[Action, ...] = ("create", "update", "unchanged", "skip_duplicate")


@dataclass
class PlannedRow:
    row_number: int
    action: Action
    label: str  # human-readable identity of the record, e.g. "CUS-900 · Lusaka Fresh Mart"
    values: dict[str, Any]
    existing_id: uuid.UUID | None = None
    matches_existing: bool = False  # true for duplicates, including ones imported anyway
    changes: list[str] = field(default_factory=list)  # field labels that an update changes
    record_id: uuid.UUID | None = None  # set once applied


@dataclass
class ImportPlan:
    target: ImportTarget
    policy: DuplicatePolicy
    rows: list[PlannedRow]

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(ACTIONS, 0)
        for row in self.rows:
            counts[row.action] += 1
        return counts


def _money(value: Decimal) -> str:
    return f"K {value:,.2f}"


def _key(value: str) -> str:
    return " ".join(value.lower().split())


def _changes(spec: TargetSpec, existing: Any, values: dict[str, Any], key_field: str) -> list[str]:
    """Field labels whose (non-empty) incoming value differs from the stored one."""
    changed = []
    for name, value in values.items():
        if name == key_field or value is None:
            continue
        if getattr(existing, name) != value:
            changed.append(spec.field(name).label)
    return changed


# --- Planners ------------------------------------------------------------------------------


def _plan_keyed(
    session: Session,
    business_id: uuid.UUID,
    rows: list[ParsedRow],
    policy: DuplicatePolicy,
    *,
    model: type[Customer] | type[Product],
    key_field: str,
    spec: TargetSpec,
) -> list[PlannedRow]:
    """Customers and products: matched on a business key (customer code / SKU)."""
    key_column = getattr(model, key_field)
    keys = {_key(r.values[key_field]) for r in rows}
    existing = {
        _key(getattr(record, key_field)): record
        for record in session.scalars(
            select(model).where(model.business_id == business_id, func.lower(key_column).in_(keys))
        )
    }
    planned = []
    for row in rows:
        label = f"{row.values[key_field]} · {row.values['name']}"
        match = existing.get(_key(row.values[key_field]))
        if match is None:
            planned.append(PlannedRow(row.row_number, "create", label, row.values))
        elif policy == "update":
            changes = _changes(spec, match, row.values, key_field)
            action: Action = "update" if changes else "unchanged"
            planned.append(
                PlannedRow(row.row_number, action, label, row.values, match.id, True, changes)
            )
        else:
            planned.append(
                PlannedRow(row.row_number, "skip_duplicate", label, row.values, match.id, True)
            )
    return planned


def _expense_key(expense_date: date, category: str, amount: Decimal, description: str) -> tuple:
    return (expense_date, category, amount, _key(description))


def _plan_expenses(
    session: Session, business_id: uuid.UUID, rows: list[ParsedRow], policy: DuplicatePolicy
) -> list[PlannedRow]:
    """Expenses have no business key: a duplicate is the same date, category, amount and
    description. This mainly catches the same file (or overlapping exports) imported twice.
    Identical rows *within* one file are all created — they are explicit in the file."""
    if not rows:
        return []
    dates = [r.values["expense_date"] for r in rows]
    existing = {
        _expense_key(e.expense_date, e.category.value, e.amount, e.description): e.id
        for e in session.scalars(
            select(Expense).where(
                Expense.business_id == business_id,
                Expense.expense_date.between(min(dates), max(dates)),
            )
        )
    }
    planned = []
    for row in rows:
        v = row.values
        label = (
            f"{v['expense_date'].strftime('%d/%m/%Y')} · {v['description']} · {_money(v['amount'])}"
        )
        match = existing.get(
            _expense_key(v["expense_date"], v["category"], v["amount"], v["description"])
        )
        if match is not None and policy == "skip":
            planned.append(PlannedRow(row.row_number, "skip_duplicate", label, v, match, True))
        else:
            planned.append(PlannedRow(row.row_number, "create", label, v, match, match is not None))
    return planned


def plan_rows(
    session: Session,
    business_id: uuid.UUID,
    target: ImportTarget,
    rows: list[ParsedRow],
    policy: DuplicatePolicy,
) -> ImportPlan:
    spec = TARGETS[target]
    if policy not in spec.duplicate_policies:
        allowed = ", ".join(spec.duplicate_policies)
        raise ValueError(
            f"'{policy}' is not a valid duplicate policy for {spec.label} ({allowed})."
        )
    if target is ImportTarget.EXPENSES:
        planned = _plan_expenses(session, business_id, rows, policy)
    elif target is ImportTarget.CUSTOMERS:
        planned = _plan_keyed(
            session, business_id, rows, policy, model=Customer, key_field="code", spec=spec
        )
    else:
        planned = _plan_keyed(
            session, business_id, rows, policy, model=Product, key_field="sku", spec=spec
        )
    return ImportPlan(target=target, policy=policy, rows=planned)


# --- Writers -------------------------------------------------------------------------------


def _expense_row(business_id: uuid.UUID, import_id: uuid.UUID, v: dict[str, Any]) -> dict[str, Any]:
    return {
        "business_id": business_id,
        "data_import_id": import_id,
        "supplier_id": None,
        "expense_date": v["expense_date"],
        "category": v["category"],
        "description": v["description"],
        "amount": v["amount"],
        "payment_method": v.get("payment_method"),
        "reference": v.get("reference"),
    }


def _customer_row(
    business_id: uuid.UUID, import_id: uuid.UUID, v: dict[str, Any]
) -> dict[str, Any]:
    return {
        "business_id": business_id,
        "data_import_id": import_id,
        "code": v["code"],
        "name": v["name"],
        "customer_type": v["customer_type"],
        "city": v["city"],
        "province": v.get("province"),
        "phone": v.get("phone"),
        "email": v.get("email"),
        "credit_limit": v.get("credit_limit") or Decimal("0"),
        "payment_terms_days": v.get("payment_terms_days") or 0,
        "customer_since": None,
        "is_active": True,
    }


def _product_row(business_id: uuid.UUID, import_id: uuid.UUID, v: dict[str, Any]) -> dict[str, Any]:
    return {
        "business_id": business_id,
        "data_import_id": import_id,
        "preferred_supplier_id": None,
        "sku": v["sku"],
        "name": v["name"],
        "category": v["category"],
        "unit_of_measure": v["unit_of_measure"],
        "unit_cost": v["unit_cost"],
        "unit_price": v["unit_price"],
        "is_active": True,
    }


# The business key used for matching is never rewritten by an update (e.g. "cus-900" in a
# file must not change the stored "CUS-900").
KEY_FIELDS: dict[ImportTarget, str] = {ImportTarget.CUSTOMERS: "code", ImportTarget.PRODUCTS: "sku"}

RowBuilder = Callable[[uuid.UUID, uuid.UUID, dict[str, Any]], dict[str, Any]]
WRITERS: dict[ImportTarget, tuple[type[Any], RowBuilder]] = {
    ImportTarget.EXPENSES: (Expense, _expense_row),
    ImportTarget.CUSTOMERS: (Customer, _customer_row),
    ImportTarget.PRODUCTS: (Product, _product_row),
}


def apply_plan(
    session: Session, business_id: uuid.UUID, import_id: uuid.UUID, plan: ImportPlan
) -> None:
    """Write the plan. Must run in the caller's transaction (the caller commits)."""
    model, build = WRITERS[plan.target]
    key_field = KEY_FIELDS.get(plan.target)
    creates = [row for row in plan.rows if row.action == "create"]
    if creates:
        payload = []
        for row in creates:
            row.record_id = uuid.uuid4()
            payload.append({"id": row.record_id, **build(business_id, import_id, row.values)})
        session.execute(insert(model), payload)

    for row in plan.rows:
        if row.action == "update" and row.existing_id is not None:
            record = session.get(model, row.existing_id)
            if record is None:  # pragma: no cover - guarded by the row lock on the import
                raise RuntimeError(f"Record {row.existing_id} disappeared during processing")
            for name, value in row.values.items():
                if value is not None and name != key_field:  # blanks never erase data
                    setattr(record, name, value)
            row.record_id = row.existing_id
        elif row.action in ("unchanged", "skip_duplicate"):
            row.record_id = row.existing_id
    session.flush()
