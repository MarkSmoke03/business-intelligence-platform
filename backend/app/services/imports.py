"""Import workflow: upload -> profile/preview -> map & validate -> (process: Phase 4).

Status transitions:
    upload  -> UPLOADED            (file parsed; columns profiled)
            -> FAILED              (file could not be parsed at all)
    validate-> VALIDATED           (every row passed)
            -> VALIDATION_FAILED   (row or mapping errors recorded in import_errors)
Processing (writing validated rows into business tables) is not implemented yet, so no
import can currently reach PROCESSING/COMPLETED. The API never claims otherwise.
"""

import logging
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.data_processing.inference import profile_columns
from app.data_processing.readers import FileParseError, ParsedTable, detect_format, read_table
from app.data_processing.targets import TARGETS, suggest_mapping
from app.data_processing.validation import validate_table
from app.models import Business, DataImport, ImportRowError, User
from app.models.enums import ImportStatus, ImportTarget
from app.schemas.imports import (
    ColumnProfileOut,
    DataImportDetail,
    ImportErrorOut,
    ImportTargetOut,
    TargetFieldOut,
)

logger = logging.getLogger(__name__)
DETAIL_ERROR_LIMIT = 200


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"


class UnsupportedFileError(AppError):
    status_code = 415
    code = "unsupported_format"


def _storage_path(stored_filename: str) -> Path:
    return get_settings().import_storage_dir / stored_filename


def list_targets() -> list[ImportTargetOut]:
    return [
        ImportTargetOut(
            target=spec.target,
            label=spec.label,
            description=spec.description,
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
        status=ImportStatus.UPLOADED,
        total_rows=0,
        error_count=0,
        detected_columns=[],
        preview_rows=[],
    )
    record.stored_filename = f"{record.id}.{file_format}"

    # Keep the original bytes: validation (and later processing) re-reads the exact file.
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
    record.total_rows = table.row_count
    record.detected_columns = [p.as_dict() for p in profile_columns(table.frame, date_format)]
    record.preview_rows = table.frame.head(settings.import_preview_rows).to_dict(orient="records")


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
    return DataImportDetail(
        **{
            field: getattr(record, field)
            for field in (
                "id",
                "original_filename",
                "file_format",
                "file_size_bytes",
                "status",
                "target_entity",
                "total_rows",
                "valid_rows",
                "invalid_rows",
                "error_count",
                "failure_reason",
                "created_at",
                "validated_at",
                "processed_at",
                "encoding",
                "delimiter",
                "preview_rows",
                "column_mapping",
            )
        },
        detected_columns=[ColumnProfileOut(**c) for c in record.detected_columns],
        suggested_mappings=suggestions,
        errors=[ImportErrorOut.model_validate(e) for e in errors],
        errors_truncated=record.error_count > len(errors) or stored_errors > len(errors),
    )


def validate_import(
    session: Session,
    business: Business,
    record: DataImport,
    target: ImportTarget,
    mapping: dict[str, str],
    today: date,
) -> DataImport:
    if record.status in (ImportStatus.FAILED, ImportStatus.PROCESSING, ImportStatus.COMPLETED):
        raise ConflictError(f"An import with status '{record.status.value}' cannot be validated.")
    settings = get_settings()
    content = _storage_path(record.stored_filename).read_bytes()
    table = read_table(record.original_filename, content, max_rows=settings.import_max_rows)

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


def delete_import(session: Session, record: DataImport) -> None:
    if record.status in (ImportStatus.PROCESSING, ImportStatus.COMPLETED):
        raise ConflictError("Processed imports cannot be deleted.")
    _storage_path(record.stored_filename).unlink(missing_ok=True)
    session.delete(record)
    session.commit()
