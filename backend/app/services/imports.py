"""Import workflow: upload -> preview -> validate -> map -> confirm (plan) -> process -> review.

Status transitions:
    upload   -> UPLOADED            file parsed, columns profiled
             -> FAILED              file could not be read at all
    validate -> VALIDATED           every row passed
             -> VALIDATION_FAILED   row or mapping problems recorded in import_errors
    process  -> COMPLETED           rows written (one transaction: all or nothing)

PROCESSING is reserved for future background processing: processing currently happens inside
a single request and transaction, so that state is never observable.
"""

import hashlib
import logging
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError, UnprocessableError
from app.data_processing.inference import profile_columns
from app.data_processing.readers import FileParseError, ParsedTable, detect_format, read_table
from app.data_processing.targets import TARGETS, DuplicatePolicy, suggest_mapping
from app.data_processing.validation import ValidationReport, validate_table
from app.models import Business, DataImport, ImportRowError, User
from app.models.enums import ImportStatus, ImportTarget
from app.schemas.imports import (
    ActionCounts,
    ColumnProfileOut,
    DataImportDetail,
    DataImportSummary,
    DuplicateFileOut,
    ImportErrorOut,
    ImportPlanOut,
    ImportTargetOut,
    ProcessingSummaryOut,
    RowOutcomeOut,
    TargetFieldOut,
)
from app.services.import_processing import ImportPlan, PlannedRow, apply_plan, plan_rows

logger = logging.getLogger(__name__)
DETAIL_ERROR_LIMIT = 200
PLAN_PREVIEW_ROWS = 200
STORED_OUTCOMES = 1_000
PROCESSABLE = (ImportStatus.VALIDATED, ImportStatus.VALIDATION_FAILED)


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"


class UnsupportedFileError(AppError):
    status_code = 415
    code = "unsupported_format"


def _storage_path(stored_filename: str) -> Path:
    return get_settings().import_storage_dir / stored_filename


def _read_stored(record: DataImport) -> ParsedTable:
    content = _storage_path(record.stored_filename).read_bytes()
    return read_table(record.original_filename, content, max_rows=get_settings().import_max_rows)


def list_targets() -> list[ImportTargetOut]:
    return [
        ImportTargetOut(
            target=spec.target,
            label=spec.label,
            description=spec.description,
            duplicate_rule=spec.duplicate_rule,
            duplicate_policies=list(spec.duplicate_policies),
            fields=[
                TargetFieldOut(
                    name=f.name,
                    label=f.label,
                    type=f.type,
                    required=f.required,
                    description=f.description,
                    choices=list(f.choices),
                    unique=f.unique,
                )
                for f in spec.fields
            ],
        )
        for spec in TARGETS.values()
    ]


# --- Upload --------------------------------------------------------------------------------


def create_import(
    session: Session, business: Business, uploaded_by: User | None, filename: str, content: bytes
) -> DataImport:
    settings = get_settings()
    if len(content) > settings.import_max_file_size_bytes:
        raise PayloadTooLargeError(
            f"The file is {len(content) / 1_048_576:.1f} MB; the limit is "
            f"{settings.import_max_file_size_mb} MB."
        )
    try:
        file_format = detect_format(filename)
    except FileParseError as exc:
        raise UnsupportedFileError(exc.message) from None

    record = DataImport(
        id=uuid.uuid4(),
        business_id=business.id,
        uploaded_by_id=uploaded_by.id if uploaded_by else None,
        original_filename=Path(filename).name[:255],
        file_format=file_format,
        file_size_bytes=len(content),
        file_sha256=hashlib.sha256(content).hexdigest(),
        status=ImportStatus.UPLOADED,
        total_rows=0,
        error_count=0,
        detected_columns=[],
        preview_rows=[],
    )
    record.stored_filename = f"{record.id}.{file_format}"

    # Keep the original bytes: validation and processing re-read the exact file.
    path = _storage_path(record.stored_filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)

    try:
        table = read_table(filename, content, max_rows=settings.import_max_rows)
    except FileParseError as exc:
        record.status = ImportStatus.FAILED
        record.failure_reason = exc.message
        record.error_count = 1
        record.errors.append(
            ImportRowError(
                row_number=None, column_name=None, error_code=exc.code, message=exc.message
            )
        )
        logger.info("Import %s (%s) failed to parse: %s", record.id, filename, exc.code)
    else:
        _apply_profile(record, table, business.date_format)
        logger.info("Import %s (%s) parsed: %d rows", record.id, filename, table.row_count)

    session.add(record)
    session.commit()
    return record


def _apply_profile(record: DataImport, table: ParsedTable, date_format: str) -> None:
    settings = get_settings()
    record.encoding = table.encoding
    record.delimiter = table.delimiter
    record.sheet_name = table.sheet_name
    record.total_rows = table.row_count
    record.detected_columns = [p.as_dict() for p in profile_columns(table.frame, date_format)]
    record.preview_rows = table.frame.head(settings.import_preview_rows).to_dict(orient="records")


# --- Read ----------------------------------------------------------------------------------


def get_import(session: Session, business_id: uuid.UUID, import_id: uuid.UUID) -> DataImport:
    record = session.get(DataImport, import_id)
    if record is None or record.business_id != business_id:
        raise NotFoundError("Import not found.")
    return record


def list_imports(session: Session, business_id: uuid.UUID, limit: int = 50) -> list[DataImport]:
    return list(
        session.scalars(
            select(DataImport)
            .where(DataImport.business_id == business_id)
            .order_by(DataImport.created_at.desc())
            .limit(limit)
        )
    )


def _result_counts(record: DataImport) -> ActionCounts | None:
    summary = record.processing_summary
    return ActionCounts(**summary["counts"]) if summary else None


def to_summary(record: DataImport) -> DataImportSummary:
    summary = DataImportSummary.model_validate(record)
    summary.result_counts = _result_counts(record)
    return summary


def _duplicate_of(session: Session, record: DataImport) -> DuplicateFileOut | None:
    """The most relevant other import of the identical file (a completed one first)."""
    if not record.file_sha256:
        return None
    candidates = session.scalars(
        select(DataImport)
        .where(
            DataImport.business_id == record.business_id,
            DataImport.file_sha256 == record.file_sha256,
            DataImport.id != record.id,
        )
        .order_by(DataImport.created_at.desc())
    ).all()
    if not candidates:
        return None
    best = next((c for c in candidates if c.status == ImportStatus.COMPLETED), candidates[0])
    return DuplicateFileOut.model_validate(best)


def to_detail(session: Session, record: DataImport) -> DataImportDetail:
    errors = session.scalars(
        select(ImportRowError)
        .where(ImportRowError.data_import_id == record.id)
        .order_by(ImportRowError.row_number.nulls_first(), ImportRowError.column_name)
        .limit(DETAIL_ERROR_LIMIT)
    ).all()
    stored_errors = session.execute(
        select(func.count(ImportRowError.id)).where(ImportRowError.data_import_id == record.id)
    ).scalar_one()
    columns = [c["name"] for c in record.detected_columns]
    suggestions = (
        {target: suggest_mapping(spec, columns) for target, spec in TARGETS.items()}
        if columns
        else {}
    )
    base = to_summary(record).model_dump()
    return DataImportDetail(
        **base,
        encoding=record.encoding,
        delimiter=record.delimiter,
        sheet_name=record.sheet_name,
        preview_rows=record.preview_rows,
        column_mapping=record.column_mapping,
        detected_columns=[ColumnProfileOut(**c) for c in record.detected_columns],
        suggested_mappings=suggestions,
        errors=[ImportErrorOut.model_validate(e) for e in errors],
        errors_truncated=record.error_count > len(errors) or stored_errors > len(errors),
        duplicate_of=_duplicate_of(session, record),
        processing_summary=(
            ProcessingSummaryOut(**record.processing_summary) if record.processing_summary else None
        ),
    )


# --- Validate ------------------------------------------------------------------------------


def validate_import(
    session: Session,
    business: Business,
    record: DataImport,
    target: ImportTarget,
    mapping: dict[str, str],
    today: date,
) -> DataImport:
    if record.status not in (ImportStatus.UPLOADED, *PROCESSABLE):
        raise ConflictError(f"An import with status '{record.status.value}' cannot be validated.")
    settings = get_settings()
    table = _read_stored(record)
    clean_mapping = {name: column for name, column in mapping.items() if column}
    report = validate_table(
        table.frame, TARGETS[target], clean_mapping, date_format=business.date_format, today=today
    )

    # Re-validation replaces any previous results.
    session.execute(delete(ImportRowError).where(ImportRowError.data_import_id == record.id))
    session.add_all(
        ImportRowError(
            data_import_id=record.id,
            row_number=issue.row_number,
            column_name=issue.column_name,
            error_code=issue.error_code,
            message=issue.message[:500],
            raw_value=issue.raw_value,
        )
        for issue in report.issues[: settings.import_max_stored_errors]
    )
    record.target_entity = target
    record.column_mapping = clean_mapping
    record.valid_rows = report.valid_rows
    record.invalid_rows = report.invalid_rows
    record.error_count = len(report.issues)
    record.status = ImportStatus.VALIDATED if report.is_valid else ImportStatus.VALIDATION_FAILED
    record.validated_at = datetime.now(UTC)
    session.commit()
    session.refresh(record)
    logger.info(
        "Import %s validated as %s: %d valid / %d invalid rows, %d issues",
        record.id,
        target.value,
        report.valid_rows,
        report.invalid_rows,
        len(report.issues),
    )
    return record


# --- Plan & process ------------------------------------------------------------------------


def _outcome(row: PlannedRow) -> RowOutcomeOut:
    return RowOutcomeOut(
        row_number=row.row_number,
        action=row.action,
        label=row.label,
        matches_existing=row.matches_existing,
        changes=row.changes,
        record_id=row.record_id,
    )


def _build_plan(
    session: Session,
    business: Business,
    record: DataImport,
    policy: DuplicatePolicy | None,
    today: date,
) -> tuple[ImportPlan, ValidationReport]:
    """Re-validate the stored file with the stored mapping, then plan every valid row.

    Re-validating (rather than trusting the earlier result) guarantees the plan is built from
    exactly the rows that will be written."""
    if record.status not in PROCESSABLE or record.target_entity is None:
        raise ConflictError(
            f"An import with status '{record.status.value}' cannot be processed. Validate it first."
        )
    spec = TARGETS[record.target_entity]
    chosen = policy or spec.duplicate_policies[0]
    if chosen not in spec.duplicate_policies:
        allowed = ", ".join(spec.duplicate_policies)
        raise UnprocessableError(f"For {spec.label}, duplicates can be handled with: {allowed}.")
    report = validate_table(
        _read_stored(record).frame,
        spec,
        record.column_mapping or {},
        date_format=business.date_format,
        today=today,
    )
    if report.has_mapping_errors:
        raise ConflictError("The column mapping has errors. Fix the mapping and validate again.")
    return plan_rows(session, business.id, record.target_entity, report.rows, chosen), report


def plan_import(
    session: Session,
    business: Business,
    record: DataImport,
    policy: DuplicatePolicy | None,
    today: date,
) -> ImportPlanOut:
    plan, report = _build_plan(session, business, record, policy, today)
    return ImportPlanOut(
        target=plan.target,
        duplicate_policy=plan.policy,
        counts=ActionCounts(**plan.counts()),
        skipped_invalid_rows=report.invalid_rows,
        rows=[_outcome(r) for r in plan.rows[:PLAN_PREVIEW_ROWS]],
        rows_truncated=len(plan.rows) > PLAN_PREVIEW_ROWS,
    )


def process_import(
    session: Session,
    business: Business,
    import_id: uuid.UUID,
    policy: DuplicatePolicy | None,
    skip_invalid_rows: bool,
    today: date,
) -> DataImport:
    """Write the import's valid rows in a single transaction.

    The import row is locked (SELECT … FOR UPDATE) so two simultaneous requests cannot
    process the same file twice: the second waits, then sees COMPLETED and is refused."""
    record = session.scalars(
        select(DataImport)
        .where(DataImport.id == import_id, DataImport.business_id == business.id)
        .with_for_update()
    ).one_or_none()
    if record is None:
        raise NotFoundError("Import not found.")
    try:
        plan, report = _build_plan(session, business, record, policy, today)
        if report.invalid_rows and not skip_invalid_rows:
            raise UnprocessableError(
                f"{report.invalid_rows} row(s) failed validation. Fix the file, or confirm that "
                "those rows should be skipped."
            )
        apply_plan(session, business.id, record.id, plan)

        outcomes = [_outcome(r) for r in plan.rows]
        record.processing_summary = ProcessingSummaryOut(
            target=plan.target,
            duplicate_policy=plan.policy,
            counts=ActionCounts(**plan.counts()),
            skipped_invalid_rows=report.invalid_rows,
            outcomes=outcomes[:STORED_OUTCOMES],
            outcomes_truncated=len(outcomes) > STORED_OUTCOMES,
        ).model_dump(mode="json")
        record.duplicate_policy = plan.policy
        record.status = ImportStatus.COMPLETED
        record.processed_at = datetime.now(UTC)
        session.commit()
    except Exception:
        session.rollback()  # nothing is written unless everything is written
        raise
    logger.info(
        "Import %s processed as %s (policy=%s): %s, %d invalid rows skipped",
        record.id,
        plan.target.value,
        plan.policy,
        plan.counts(),
        report.invalid_rows,
    )
    session.refresh(record)
    return record


def delete_import(session: Session, record: DataImport) -> None:
    if record.status in (ImportStatus.PROCESSING, ImportStatus.COMPLETED):
        raise ConflictError(
            "Processed imports cannot be deleted: they are the audit trail for the records "
            "they created or updated."
        )
    _storage_path(record.stored_filename).unlink(missing_ok=True)
    session.delete(record)
    session.commit()
