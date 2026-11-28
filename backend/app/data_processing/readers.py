"""Reading uploaded files into a uniform table of strings.

All values are kept as *strings* at this stage: typing happens during validation, against
the chosen target schema. This keeps parsing and business validation separate, and means
we never silently coerce "007" to 7 or "1/2/2026" to the wrong date.

Each format only has to turn the file into numbered rows of strings; `_build_table` applies
the same structural checks to every format (headers, blank and ragged rows, row limit).
"""

import csv
import io
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

SUPPORTED_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx"}
_CANDIDATE_DELIMITERS = ",;\t|"


class FileParseError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ParsedTable:
    frame: pd.DataFrame  # every cell a stripped string ("" if empty); index = spreadsheet row
    encoding: str | None = None  # CSV only
    delimiter: str | None = None  # CSV only
    sheet_name: str | None = None  # Excel only: the sheet that was read
    other_sheets: list[str] = field(default_factory=list)  # Excel only: sheets not read

    @property
    def columns(self) -> list[str]:
        return [str(c) for c in self.frame.columns]

    @property
    def row_count(self) -> int:
        return len(self.frame)


def detect_format(filename: str) -> str:
    extension = Path(filename).suffix.lower()
    if extension in SUPPORTED_EXTENSIONS:
        return SUPPORTED_EXTENSIONS[extension]
    if extension == ".xls":
        raise FileParseError(
            "unsupported_format",
            "The old Excel 97–2003 (.xls) format is not supported. Save it as .xlsx or CSV.",
        )
    raise FileParseError(
        "unsupported_format", f"'{extension or filename}' files are not supported."
    )


def _build_table(numbered_rows: Iterable[tuple[int, list[str]]], *, max_rows: int) -> pd.DataFrame:
    """Shared structural checks. Rows arrive as (spreadsheet row number, stripped values)."""
    rows_iter: Iterator[tuple[int, list[str]]] = iter(numbered_rows)

    # The header is the first non-blank row.
    header: list[str] = []
    for _, values in rows_iter:
        if any(values):
            header = values
            break
    while header and not header[-1]:
        header.pop()  # trailing empty header cells (formatted but unused columns)
    if not header:
        raise FileParseError("missing_header", "The first row must contain column names.")
    blank = [i + 1 for i, h in enumerate(header) if not h]
    if blank:
        raise FileParseError(
            "blank_column_name",
            f"Column {', '.join(map(str, blank))} has no name in the header row.",
        )
    lowered = [h.lower() for h in header]
    duplicates = sorted({h for h in header if lowered.count(h.lower()) > 1})
    if duplicates:
        raise FileParseError(
            "duplicate_column_name", f"Duplicate column names: {', '.join(duplicates)}."
        )

    width = len(header)
    rows: list[list[str]] = []
    line_numbers: list[int] = []
    too_long: list[int] = []
    for line, values in rows_iter:
        if not any(values):
            continue  # skip blank rows but keep their numbering
        if any(values[width:]):
            too_long.append(line)  # data beyond the last named column would be lost
            continue
        values = values[:width]
        # Exports often omit trailing empty cells: pad them.
        rows.append(values + [""] * (width - len(values)))
        line_numbers.append(line)
        if len(rows) > max_rows:
            raise FileParseError("too_many_rows", f"The file has more than {max_rows:,} data rows.")

    if too_long:
        shown = ", ".join(map(str, too_long[:5])) + (" …" if len(too_long) > 5 else "")
        raise FileParseError(
            "too_many_fields",
            f"{len(too_long)} row(s) have values beyond the last named column (rows {shown}). "
            "Check for unquoted commas in text values, or add a column name.",
        )
    if not rows:
        raise FileParseError("no_data_rows", "The file has a header row but no data rows.")

    # The index carries each row's spreadsheet row number, used in validation messages.
    return pd.DataFrame(rows, columns=header, index=pd.Index(line_numbers, name="line"), dtype=str)


# --- CSV ----------------------------------------------------------------------------------


def _decode(content: bytes) -> tuple[str, str]:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise FileParseError("unreadable_encoding", "The file's text encoding could not be read.")


def _detect_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=_CANDIDATE_DELIMITERS).delimiter
    except csv.Error:
        return ","


def read_csv(content: bytes, *, max_rows: int) -> ParsedTable:
    """Parsed with the csv module rather than pandas.read_csv: pandas silently "repairs"
    duplicate headers and ragged rows (shifting data into an index column), and we must
    report those problems instead."""
    if not content.strip():
        raise FileParseError("empty_file", "The file is empty.")
    text, encoding = _decode(content)
    delimiter = _detect_delimiter(text[:8192])
    reader = csv.reader(io.StringIO(text), delimiter=delimiter, skipinitialspace=True)
    try:
        numbered = ((line, [v.strip() for v in record]) for line, record in enumerate(reader, 1))
        frame = _build_table(numbered, max_rows=max_rows)
    except csv.Error as exc:
        raise FileParseError("malformed_csv", f"The file is not valid CSV: {exc}.") from None
    return ParsedTable(frame=frame, encoding=encoding, delimiter=delimiter)


# --- Excel --------------------------------------------------------------------------------


def excel_cell_to_text(value: object) -> str:
    """Render a typed Excel cell as the text a user sees, so both formats validate alike."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0) else value.isoformat(" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        # Excel stores numbers as binary floats, so 1234.56 may arrive as 1234.5600000000002.
        # Ten decimal places removes that noise without hiding genuine extra precision.
        text = f"{value:.10f}".rstrip("0").rstrip(".")
        return "0" if text in ("", "-0") else text
    return str(value).strip()


def read_xlsx(content: bytes, *, max_rows: int) -> ParsedTable:
    """Read the first worksheet. Formula cells use the value Excel last calculated."""
    if not content:
        raise FileParseError("empty_file", "The file is empty.")
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError):
        raise FileParseError(
            "unreadable_workbook", "The file is not a valid Excel (.xlsx) workbook."
        ) from None
    try:
        if not workbook.worksheets:
            raise FileParseError("no_worksheets", "The workbook has no worksheets.")
        sheet = workbook.worksheets[0]
        numbered = (
            (line, [excel_cell_to_text(v) for v in values])
            for line, values in enumerate(sheet.iter_rows(values_only=True), 1)
        )
        frame = _build_table(numbered, max_rows=max_rows)
        return ParsedTable(
            frame=frame,
            sheet_name=sheet.title,
            other_sheets=[ws.title for ws in workbook.worksheets[1:]],
        )
    finally:
        workbook.close()


def read_table(filename: str, content: bytes, *, max_rows: int) -> ParsedTable:
    file_format = detect_format(filename)
    if file_format == "xlsx":
        return read_xlsx(content, max_rows=max_rows)
    return read_csv(content, max_rows=max_rows)
