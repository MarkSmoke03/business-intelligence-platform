"""Row-level validation of an imported table against a target schema.

Validation and transformation are the same operation: `coerce_value` either returns the
typed value that will be written to the database or raises a FieldError explaining why it
can't. So a row that passes validation is guaranteed to be written exactly as validated.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

import pandas as pd

from app.data_processing import parsers
from app.data_processing.targets import FieldSpec, TargetSpec


@dataclass(frozen=True)
class Issue:
    row_number: int | None  # spreadsheet row number (header = row 1); None for file-level
    column_name: str | None
    error_code: str
    message: str
    raw_value: str | None = None


@dataclass(frozen=True)
class ParsedRow:
    row_number: int
    values: dict[str, Any]  # field name -> typed value (None when an optional cell is empty)


@dataclass
class ValidationReport:
    total_rows: int
    valid_rows: int = 0
    invalid_rows: int = 0
    issues: list[Issue] = field(default_factory=list)
    rows: list[ParsedRow] = field(default_factory=list)  # valid rows only, typed

    @property
    def is_valid(self) -> bool:
        return not self.issues

    @property
    def has_mapping_errors(self) -> bool:
        """Problems with the mapping itself (not with individual rows) block processing."""
        return any(i.row_number is None for i in self.issues)


class FieldError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def check_mapping(spec: TargetSpec, mapping: dict[str, str], columns: list[str]) -> list[Issue]:
    """Structural problems with the column mapping itself (no row data involved)."""
    issues: list[Issue] = []
    known_fields = {f.name for f in spec.fields}
    for field_name, column in mapping.items():
        if field_name not in known_fields:
            message = f"'{field_name}' is not a field of {spec.label}."
            issues.append(Issue(None, column, "unknown_field", message))
        if column not in columns:
            message = f"Column '{column}' is not in the file."
            issues.append(Issue(None, column, "unknown_column", message))
    for f in spec.fields:
        if f.required and f.name not in mapping:
            message = f"Required field '{f.label}' is not mapped to a column."
            issues.append(Issue(None, None, "required_field_unmapped", message))
    mapped_columns = list(mapping.values())
    for column in sorted({c for c in mapped_columns if mapped_columns.count(c) > 1}):
        message = f"Column '{column}' is mapped to more than one field."
        issues.append(Issue(None, column, "column_mapped_twice", message))
    return issues


def _check_range(spec: FieldSpec, number: Decimal | int) -> None:
    if spec.min_value is not None:
        too_small = number <= spec.min_value if spec.exclusive_min else number < spec.min_value
        if too_small:
            qualifier = "greater than" if spec.exclusive_min else "at least"
            raise FieldError("out_of_range", f"{spec.label} must be {qualifier} {spec.min_value}.")
    if spec.max_value is not None and number > spec.max_value:
        raise FieldError("out_of_range", f"{spec.label} must be at most {spec.max_value:,}.")


def coerce_value(spec: FieldSpec, raw: str, *, date_format: str, today: date) -> Any:
    """Convert a raw cell to the value stored in the database, or raise FieldError.

    Returns None for an empty optional cell.
    """
    if raw == "":
        if spec.required:
            raise FieldError("required", f"{spec.label} is required.")
        return None
    if spec.max_length is not None and len(raw) > spec.max_length:
        raise FieldError("too_long", f"{spec.label} must be at most {spec.max_length} characters.")
    try:
        match spec.type:
            case "decimal":
                number = parsers.parse_decimal(raw)
                _check_range(spec, number)
                return number
            case "integer":
                integer = parsers.parse_integer(raw)
                _check_range(spec, integer)
                return integer
            case "date":
                parsed = parsers.parse_date(raw, date_format)
                if spec.not_in_future and parsed > today:
                    raise FieldError(
                        "date_in_future", f"{spec.label} {parsed.isoformat()} is in the future."
                    )
                return parsed
            case "choice":
                choice = parsers.normalise_choice(raw)
                if choice not in spec.choices:
                    allowed = ", ".join(spec.choices)
                    raise FieldError(
                        "invalid_choice",
                        f"'{raw}' is not a valid {spec.label.lower()}. Allowed: {allowed}.",
                    )
                return choice
            case "email":
                if not parsers.is_email(raw):
                    raise FieldError("invalid_email", f"'{raw}' is not a valid email address.")
                return raw.strip().lower()
            case _:
                return raw
    except FieldError:
        raise
    except ValueError as exc:
        raise FieldError(f"invalid_{spec.type}", f"{spec.label}: {exc}.") from None


def validate_table(
    frame: pd.DataFrame, spec: TargetSpec, mapping: dict[str, str], *, date_format: str, today: date
) -> ValidationReport:
    report = ValidationReport(total_rows=len(frame))
    structural = check_mapping(spec, mapping, [str(c) for c in frame.columns])
    if structural:
        report.issues = structural
        report.invalid_rows = report.total_rows
        return report

    invalid_rows: set[int] = set()
    parsed: dict[int, dict[str, Any]] = {}
    mapped = [(spec.field(name), column) for name, column in mapping.items()]
    # The frame index holds each row's spreadsheet row number (see readers).
    for index, *row in frame[[c for _, c in mapped]].itertuples(index=True, name=None):
        line = int(index)
        values: dict[str, Any] = {}
        for (field_spec, column), raw in zip(mapped, row, strict=True):
            try:
                values[field_spec.name] = coerce_value(
                    field_spec, raw, date_format=date_format, today=today
                )
            except FieldError as error:
                report.issues.append(Issue(line, column, error.code, error.message, raw or None))
                invalid_rows.add(line)
        parsed[line] = values

    # Uniqueness within the file (e.g. two rows with the same SKU).
    for field_spec, column in mapped:
        if not field_spec.unique:
            continue
        values_lower = frame[column].str.lower()
        duplicated = frame[(values_lower != "") & values_lower.duplicated(keep="first")]
        for index in duplicated.index:
            line = int(index)
            raw = str(frame.at[index, column])
            message = f"{field_spec.label} '{raw}' appears more than once in the file."
            report.issues.append(Issue(line, column, "duplicate_value", message, raw))
            invalid_rows.add(line)

    report.issues.sort(key=lambda i: (i.row_number or 0, i.column_name or ""))
    report.invalid_rows = len(invalid_rows)
    report.valid_rows = report.total_rows - report.invalid_rows
    report.rows = [ParsedRow(line, v) for line, v in parsed.items() if line not in invalid_rows]
    return report
