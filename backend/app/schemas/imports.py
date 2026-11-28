import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.enums import ImportStatus, ImportTarget
from app.schemas.common import ApiModel


class ColumnProfileOut(ApiModel):
    name: str
    inferred_type: Literal["empty", "integer", "decimal", "date", "text"]
    empty_count: int
    unique_count: int
    sample_values: list[str]


class ImportErrorOut(ApiModel):
    row_number: int | None
    column_name: str | None
    error_code: str
    message: str
    raw_value: str | None


class DataImportSummary(ApiModel):
    id: uuid.UUID
    original_filename: str
    file_format: str
    file_size_bytes: int
    status: ImportStatus
    target_entity: ImportTarget | None
    total_rows: int
    valid_rows: int | None
    invalid_rows: int | None
    error_count: int
    failure_reason: str | None
    created_at: datetime
    validated_at: datetime | None
    processed_at: datetime | None


class DataImportDetail(DataImportSummary):
    encoding: str | None
    delimiter: str | None
    detected_columns: list[ColumnProfileOut]
    preview_rows: list[dict[str, str]]
    column_mapping: dict[str, str] | None
    suggested_mappings: dict[ImportTarget, dict[str, str]]
    errors: list[ImportErrorOut]
    errors_truncated: bool


class ValidateImportIn(ApiModel):
    target_entity: ImportTarget
    column_mapping: dict[str, str] = Field(
        description="Maps target field name -> source column name. Unmapped optional fields "
        "are simply omitted."
    )


class TargetFieldOut(ApiModel):
    name: str
    label: str
    type: str
    required: bool
    description: str
    choices: list[str]
    unique: bool


class ImportTargetOut(ApiModel):
    target: ImportTarget
    label: str
    description: str
    fields: list[TargetFieldOut]
