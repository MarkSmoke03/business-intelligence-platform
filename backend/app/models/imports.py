"""Records of user file imports and the row-level problems found in them."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import ImportStatus, ImportTarget


class DataImport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "data_imports"

    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(255))
    file_format: Mapped[str] = mapped_column(String(16))  # "csv" | "xlsx"
    file_size_bytes: Mapped[int] = mapped_column(BigInteger)
    # SHA-256 of the uploaded bytes: detects the same file being imported twice.
    file_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    encoding: Mapped[str | None] = mapped_column(String(32))
    delimiter: Mapped[str | None] = mapped_column(String(4))
    sheet_name: Mapped[str | None] = mapped_column(String(100))  # Excel: the sheet that was read
    status: Mapped[ImportStatus] = mapped_column(str_enum(ImportStatus, "import_status"))
    target_entity: Mapped[ImportTarget | None] = mapped_column(
        str_enum(ImportTarget, "import_target")
    )
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    valid_rows: Mapped[int | None] = mapped_column(Integer)
    invalid_rows: Mapped[int | None] = mapped_column(Integer)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    # [{"name": "Amount", "inferred_type": "decimal", "empty_count": 0, "sample_values": [...]}]
    detected_columns: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    preview_rows: Mapped[list[dict[str, str]]] = mapped_column(JSONB, default=list)
    # {"<target field>": "<source column>"}
    column_mapping: Mapped[dict[str, str] | None] = mapped_column(JSONB)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    duplicate_policy: Mapped[str | None] = mapped_column(String(32))
    # Counts and a per-row outcome list written when the import is processed.
    processing_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    errors: Mapped[list["ImportRowError"]] = relationship(
        back_populates="data_import",
        cascade="all, delete-orphan",
        order_by="ImportRowError.row_number",
    )


class ImportRowError(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One validation problem in an imported file.

    Named ImportRowError (table `import_errors`) because `ImportError` is a Python built-in."""

    __tablename__ = "import_errors"

    data_import_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("data_imports.id", ondelete="CASCADE"), index=True
    )
    row_number: Mapped[int | None] = mapped_column(Integer)  # 1-based data row; None = file-level
    column_name: Mapped[str | None] = mapped_column(String(255))
    error_code: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(String(500))
    raw_value: Mapped[str | None] = mapped_column(Text)

    data_import: Mapped[DataImport] = relationship(back_populates="errors")
