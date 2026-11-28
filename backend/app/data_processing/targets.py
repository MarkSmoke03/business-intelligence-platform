"""Declarative schemas describing what each import target expects.

Adding a new import type means adding a TargetSpec here; validation and the column-mapping
UI are driven entirely by these definitions.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

from app.models.enums import CustomerType, ExpenseCategory, ImportTarget, PaymentMethod

FieldType = Literal["text", "decimal", "integer", "date", "choice", "email"]


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str
    type: FieldType
    required: bool = False
    description: str = ""
    max_length: int | None = None
    min_value: Decimal | None = None
    exclusive_min: bool = False
    choices: tuple[str, ...] = ()
    unique: bool = False  # must be unique within the file
    not_in_future: bool = False
    aliases: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class TargetSpec:
    target: ImportTarget
    label: str
    description: str
    fields: tuple[FieldSpec, ...]

    def field(self, name: str) -> FieldSpec:
        return next(f for f in self.fields if f.name == name)


def _values(enum_cls: type) -> tuple[str, ...]:
    return tuple(member.value for member in enum_cls)


EXPENSES = TargetSpec(
    target=ImportTarget.EXPENSES,
    label="Expenses",
    description="Operating expenses such as fuel, rent, salaries and utilities.",
    fields=(
        FieldSpec(
            "expense_date",
            "Date",
            "date",
            required=True,
            not_in_future=True,
            description="Date the expense was incurred.",
            aliases=("date", "expense date", "transaction date", "txn date"),
        ),
        FieldSpec(
            "category",
            "Category",
            "choice",
            required=True,
            choices=_values(ExpenseCategory),
            aliases=("category", "expense category", "expense type", "type"),
        ),
        FieldSpec(
            "description",
            "Description",
            "text",
            required=True,
            max_length=300,
            aliases=("description", "details", "narration", "memo", "particulars"),
        ),
        FieldSpec(
            "amount",
            "Amount (ZMW)",
            "decimal",
            required=True,
            min_value=Decimal("0"),
            exclusive_min=True,
            aliases=("amount", "amount zmw", "value", "total", "cost"),
        ),
        FieldSpec(
            "payment_method",
            "Payment method",
            "choice",
            choices=_values(PaymentMethod),
            aliases=("payment method", "method", "paid by", "payment type"),
        ),
        FieldSpec(
            "reference",
            "Reference",
            "text",
            max_length=64,
            aliases=("reference", "ref", "receipt no", "receipt number", "voucher"),
        ),
    ),
)

CUSTOMERS = TargetSpec(
    target=ImportTarget.CUSTOMERS,
    label="Customers",
    description="Customer accounts with contact details and credit terms.",
    fields=(
        FieldSpec(
            "code",
            "Customer code",
            "text",
            required=True,
            max_length=32,
            unique=True,
            aliases=("code", "customer code", "account", "account no", "customer id"),
        ),
        FieldSpec(
            "name",
            "Name",
            "text",
            required=True,
            max_length=200,
            aliases=("name", "customer", "customer name", "business name"),
        ),
        FieldSpec(
            "customer_type",
            "Customer type",
            "choice",
            required=True,
            choices=_values(CustomerType),
            aliases=("type", "customer type", "segment"),
        ),
        FieldSpec(
            "city",
            "City / town",
            "text",
            required=True,
            max_length=100,
            aliases=("city", "town", "location"),
        ),
        FieldSpec("province", "Province", "text", max_length=100, aliases=("province", "region")),
        FieldSpec(
            "phone",
            "Phone",
            "text",
            max_length=32,
            aliases=("phone", "phone number", "mobile", "tel"),
        ),
        FieldSpec("email", "Email", "email", max_length=254, aliases=("email", "email address")),
        FieldSpec(
            "credit_limit",
            "Credit limit (ZMW)",
            "decimal",
            min_value=Decimal("0"),
            aliases=("credit limit", "limit"),
        ),
        FieldSpec(
            "payment_terms_days",
            "Payment terms (days)",
            "integer",
            min_value=Decimal("0"),
            aliases=("payment terms", "terms", "terms days"),
        ),
    ),
)

PRODUCTS = TargetSpec(
    target=ImportTarget.PRODUCTS,
    label="Products",
    description="Product catalogue with costs and selling prices.",
    fields=(
        FieldSpec(
            "sku",
            "SKU",
            "text",
            required=True,
            max_length=64,
            unique=True,
            aliases=("sku", "item code", "product code", "code"),
        ),
        FieldSpec(
            "name",
            "Name",
            "text",
            required=True,
            max_length=200,
            aliases=("name", "product", "product name", "item", "description"),
        ),
        FieldSpec(
            "category",
            "Category",
            "text",
            required=True,
            max_length=100,
            aliases=("category", "product category", "group"),
        ),
        FieldSpec(
            "unit_of_measure",
            "Unit of measure",
            "text",
            required=True,
            max_length=50,
            aliases=("unit", "uom", "unit of measure", "pack size"),
        ),
        FieldSpec(
            "unit_cost",
            "Unit cost (ZMW)",
            "decimal",
            required=True,
            min_value=Decimal("0"),
            aliases=("cost", "unit cost", "cost price"),
        ),
        FieldSpec(
            "unit_price",
            "Unit price (ZMW)",
            "decimal",
            required=True,
            min_value=Decimal("0"),
            aliases=("price", "unit price", "selling price", "sale price"),
        ),
    ),
)

TARGETS: dict[ImportTarget, TargetSpec] = {t.target: t for t in (EXPENSES, CUSTOMERS, PRODUCTS)}


def _normalise_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def suggest_mapping(spec: TargetSpec, columns: list[str]) -> dict[str, str]:
    """Propose {field name: column name} by matching headers against names and aliases."""
    normalised = {_normalise_header(c): c for c in columns}
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for f in spec.fields:
        for candidate in (f.name.replace("_", " "), f.label, *f.aliases):
            column = normalised.get(_normalise_header(candidate))
            if column and column not in used:
                mapping[f.name] = column
                used.add(column)
                break
    return mapping
