import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.data_processing.targets import DuplicatePolicy
from app.models.enums import ImportStatus, ImportTarget
from app.schemas.common import ApiModel

PlanAction = Literal["create", "update", "unchanged", "skip_duplicate"]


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


class ActionCounts(ApiModel):
    create: int = 0
    update: int = 0
    unchanged: int = 0
    skip_duplicate: int = 0


class RowOutcomeOut(ApiModel):
    row_number: int
    action: PlanAction
    label: str
    matches_existing: bool
    changes: list[str]
    record_id: uuid.UUID | None = None


class ProcessingSummaryOut(ApiModel):
    target: ImportTarget
    duplicate_policy: DuplicatePolicy
    counts: ActionCounts
    skipped_invalid_rows: int
    outcomes: list[RowOutcomeOut]
    outcomes_truncated: bool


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
    result_counts: ActionCounts | None = None  # set once processed


class DuplicateFileOut(ApiModel):
    """Another import of byte-for-byte the same file."""

    id: uuid.UUID
    original_filename: str
    status: ImportStatus
    created_at: datetime
    processed_at: datetime | None


class DataImportDetail(DataImportSummary):
    encoding: str | None
    delimiter: str | None
    sheet_name: str | None
    detected_columns: list[ColumnProfileOut]
    preview_rows: list[dict[str, str]]
    column_mapping: dict[str, str] | None
    suggested_mappings: dict[ImportTarget, dict[str, str]]
    errors: list[ImportErrorOut]
    errors_truncated: bool
    duplicate_of: DuplicateFileOut | None
    processing_summary: ProcessingSummaryOut | None


class ValidateImportIn(ApiModel):
    target_entity: ImportTarget
    column_mapping: dict[str, str] = Field(
        description="Maps target field name -> source column name. Unmapped optional fields "
        "are simply omitted."
    )


class PlanImportIn(ApiModel):
    duplicate_policy: DuplicatePolicy | None = Field(
        default=None,
        description="What to do with rows matching existing records. "
        "Defaults to the target's first policy (always 'skip').",
    )


class ProcessImportIn(PlanImportIn):
    skip_invalid_rows: bool = Field(
        default=False,
        description="Must be true when some rows failed validation: those rows are not "
        "imported. Guards against importing a partial file by accident.",
    )


class ImportPlanOut(ApiModel):
    """A dry run: what processing would do right now. Nothing is written."""

    target: ImportTarget
    duplicate_policy: DuplicatePolicy
    counts: ActionCounts
    skipped_invalid_rows: int
    rows: list[RowOutcomeOut]
    rows_truncated: bool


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
    duplicate_rule: str
    duplicate_policies: list[DuplicatePolicy]
    fields: list[TargetFieldOut]
