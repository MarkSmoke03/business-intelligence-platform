"""Row-level validation of an imported table against a target schema."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

import pandas as pd

from app.data_processing import parsers
from app.data_processing.targets import FieldSpec, TargetSpec


@dataclass(frozen=True)
class Issue:
    row_number: int | None  # spreadsheet line number (header = line 1); None for file-level
    column_name: str | None
    error_code: str
    message: str
    raw_value: str | None = None


@dataclass
class ValidationReport:
    total_rows: int
    valid_rows: int = 0
    invalid_rows: int = 0
    issues: list[Issue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.issues


def check_mapping(spec: TargetSpec, mapping: dict[str, str], columns: list[str]) -> list[Issue]:
    """Structural problems with the column mapping itself (no row data involved)."""
    issues: list[Issue] = []
    known_fields = {f.name for f in spec.fields}
    for field_name, column in mapping.items():
        if field_name not in known_fields:
            issues.append(
                Issue(
                    None, column, "unknown_field", f"'{field_name}' is not a field of {spec.label}."
                )
            )
        if column not in columns:
            issues.append(
                Issue(None, column, "unknown_column", f"Column '{column}' is not in the file.")
            )
    for f in spec.fields:
        if f.required and f.name not in mapping:
            issues.append(
                Issue(
                    None,
                    None,
                    "required_field_unmapped",
                    f"Required field '{f.label}' is not mapped to a column.",
                )
            )
    mapped_columns = list(mapping.values())
    for column in sorted({c for c in mapped_columns if mapped_columns.count(c) > 1}):
        issues.append(
            Issue(
                None,
                column,
                "column_mapped_twice",
                f"Column '{column}' is mapped to more than one field.",
            )
        )
    return issues


def _check_value(
    spec: FieldSpec, raw: str, date_format: str, today: date
) -> tuple[str, str] | None:
    """Return (error_code, message) if `raw` is invalid for `spec`, else None."""
    if raw == "":
        return ("required", f"{spec.label} is required.") if spec.required else None
    if spec.max_length is not None and len(raw) > spec.max_length:
        return "too_long", f"{spec.label} must be at most {spec.max_length} characters."
    try:
        match spec.type:
            case "decimal":
                number: Decimal | int = parsers.parse_decimal(raw)
            case "integer":
                number = parsers.parse_integer(raw)
            case "date":
                parsed = parsers.parse_date(raw, date_format)
                if spec.not_in_future and parsed > today:
                    return "date_in_future", f"{spec.label} {parsed.isoformat()} is in the future."
                return None
            case "choice":
                if parsers.normalise_choice(raw) not in spec.choices:
                    allowed = ", ".join(spec.choices)
                    return (
                        "invalid_choice",
                        f"'{raw}' is not a valid {spec.label.lower()}. Allowed: {allowed}.",
                    )
                return None
            case "email":
                return (
                    None
                    if parsers.is_email(raw)
                    else ("invalid_email", f"'{raw}' is not a valid email address.")
                )
            case _:
                return None
    except ValueError as exc:
        return f"invalid_{spec.type}", f"{spec.label}: {exc}."
    if spec.min_value is not None:
        too_small = number <= spec.min_value if spec.exclusive_min else number < spec.min_value
        if too_small:
            qualifier = "greater than" if spec.exclusive_min else "at least"
            return "out_of_range", f"{spec.label} must be {qualifier} {spec.min_value}."
    return None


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
    mapped = [(spec.field(name), column) for name, column in mapping.items()]
    # The frame index holds each row's spreadsheet row number (see readers.read_csv).
    for index, *row in frame[[c for _, c in mapped]].itertuples(index=True, name=None):
        line = int(index)
        for (field_spec, column), raw in zip(mapped, row, strict=True):
            problem = _check_value(field_spec, raw, date_format, today)
            if problem:
                code, message = problem
                report.issues.append(Issue(line, column, code, message, raw or None))
                invalid_rows.add(line)

    # Uniqueness within the file (e.g. two rows with the same SKU).
    for field_spec, column in mapped:
        if not field_spec.unique:
            continue
        values = frame[column].str.lower()
        duplicated = frame[(values != "") & values.duplicated(keep="first")]
        for index in duplicated.index:
            line = int(index)
            raw = str(frame.at[index, column])
            report.issues.append(
                Issue(
                    line,
                    column,
                    "duplicate_value",
                    f"{field_spec.label} '{raw}' appears more than once in the file.",
                    raw,
                )
            )
            invalid_rows.add(line)

    report.issues.sort(key=lambda i: (i.row_number or 0, i.column_name or ""))
    report.invalid_rows = len(invalid_rows)
    report.valid_rows = report.total_rows - report.invalid_rows
    return report
