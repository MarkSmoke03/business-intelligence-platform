"""Reading uploaded files into a uniform table of strings.

All values are kept as *strings* at this stage: typing happens during validation, against
the chosen target schema. This keeps parsing and business validation separate, and means
we never silently coerce "007" to 7 or "1/2/2026" to the wrong date.

New formats (e.g. Excel) only need a new reader that returns a ParsedTable.
"""

import csv
import io
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SUPPORTED_EXTENSIONS = {".csv": "csv"}
PLANNED_EXTENSIONS = {".xlsx": "xlsx", ".xls": "xls"}
_CANDIDATE_DELIMITERS = ",;\t|"


class FileParseError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ParsedTable:
    frame: pd.DataFrame  # every cell a stripped string ("" if empty); index = spreadsheet row
    encoding: str
    delimiter: str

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
    if extension in PLANNED_EXTENSIONS:
        raise FileParseError(
            "unsupported_format",
            "Excel files are not supported yet. Save the sheet as CSV and upload that instead.",
        )
    raise FileParseError(
        "unsupported_format", f"'{extension or filename}' files are not supported."
    )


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
    if not content.strip():
        raise FileParseError("empty_file", "The file is empty.")
    text, encoding = _decode(content)
    delimiter = _detect_delimiter(text[:8192])

    # We parse with the csv module rather than pandas.read_csv so that structural problems are
    # reported instead of silently "fixed" (pandas renames duplicate headers and, for rows with
    # extra fields, quietly shifts data into an index column).
    reader = csv.reader(io.StringIO(text), delimiter=delimiter, skipinitialspace=True)
    try:
        header = [h.strip() for h in next(reader, [])]
        if not any(header):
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

        rows: list[list[str]] = []
        line_numbers: list[int] = []  # spreadsheet row numbers (header = 1)
        too_long: list[int] = []
        for line, record in enumerate(reader, start=2):
            values = [v.strip() for v in record]
            if not any(values):
                continue  # skip blank lines but keep counting them
            if len(values) > len(header):
                too_long.append(line)
                continue
            # Spreadsheet exports often omit trailing empty cells: pad them.
            rows.append(values + [""] * (len(header) - len(values)))
            line_numbers.append(line)
            if len(rows) > max_rows:
                raise FileParseError(
                    "too_many_rows", f"The file has more than {max_rows:,} data rows."
                )
    except csv.Error as exc:
        raise FileParseError("malformed_csv", f"The file is not valid CSV: {exc}.") from None

    if too_long:
        shown = ", ".join(map(str, too_long[:5])) + (" …" if len(too_long) > 5 else "")
        raise FileParseError(
            "too_many_fields",
            f"{len(too_long)} row(s) have more values than there are columns (rows {shown}). "
            "Check for unquoted commas in text values.",
        )

    # The index carries each row's spreadsheet line number, used in validation messages.
    frame = pd.DataFrame(rows, columns=header, index=pd.Index(line_numbers, name="line"), dtype=str)

    if frame.empty:
        raise FileParseError("no_data_rows", "The file has a header row but no data rows.")
    return ParsedTable(frame=frame, encoding=encoding, delimiter=delimiter)


def read_table(filename: str, content: bytes, *, max_rows: int) -> ParsedTable:
    file_format = detect_format(filename)
    if file_format == "csv":
        return read_csv(content, max_rows=max_rows)
    raise FileParseError("unsupported_format", f"No reader for {file_format}.")  # pragma: no cover
