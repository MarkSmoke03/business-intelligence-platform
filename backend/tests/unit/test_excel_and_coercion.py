import io
from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import Workbook

from app.data_processing.readers import FileParseError, excel_cell_to_text, read_xlsx
from app.data_processing.targets import CUSTOMERS, EXPENSES
from app.data_processing.validation import FieldError, coerce_value, validate_table

TODAY = date(2026, 11, 27)


def workbook_bytes(rows: list[list[object]], extra_sheets: tuple[str, ...] = ()) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Expenses"
    for row in rows:
        ws.append(row)
    for name in extra_sheets:
        wb.create_sheet(name)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


class TestExcelCells:
    @pytest.mark.parametrize(
        ("value", "text"),
        [
            (None, ""),
            (4850, "4850"),
            (4850.0, "4850"),
            (950.5, "950.5"),
            (1234.5600000000002, "1234.56"),  # binary float noise removed
            (0.1 + 0.2, "0.3"),
            (-320.0, "-320"),
            (datetime(2026, 11, 3), "2026-11-03"),
            (date(2026, 11, 3), "2026-11-03"),
            (True, "TRUE"),
            ("  Diesel  ", "Diesel"),
        ],
    )
    def test_cell_to_text(self, value: object, text: str) -> None:
        assert excel_cell_to_text(value) == text


class TestReadXlsx:
    def test_reads_first_sheet_with_typed_cells(self) -> None:
        content = workbook_bytes(
            [
                ["Date", "Category", "Description", "Amount (ZMW)", None],  # trailing empty header
                [datetime(2026, 11, 3), "Transport", "Diesel", 4850.0, None],
                [None, None, None, None, None],  # blank row: skipped, numbering kept
                [datetime(2026, 11, 5), "Utilities", "Electricity", 1234.5600000000002, None],
            ],
            extra_sheets=("Notes",),
        )
        table = read_xlsx(content, max_rows=100)
        assert table.columns == ["Date", "Category", "Description", "Amount (ZMW)"]
        assert list(table.frame.index) == [2, 4]
        assert table.frame.iloc[1].tolist() == ["2026-11-05", "Utilities", "Electricity", "1234.56"]
        assert (table.sheet_name, table.other_sheets) == ("Expenses", ["Notes"])

    def test_excel_rows_validate_like_csv(self) -> None:
        from app.data_processing.targets import suggest_mapping

        content = workbook_bytes(
            [
                ["Date", "Category", "Description", "Amount"],
                [datetime(2026, 11, 3), "Rent", "Office", 9500],
            ]
        )
        table = read_xlsx(content, max_rows=100)
        mapping = suggest_mapping(EXPENSES, table.columns)
        report = validate_table(
            table.frame, EXPENSES, mapping, date_format="DD/MM/YYYY", today=TODAY
        )
        assert report.is_valid
        assert report.rows[0].values["amount"] == Decimal("9500")
        assert report.rows[0].values["expense_date"] == date(2026, 11, 3)

    def test_values_beyond_header_rejected(self) -> None:
        content = workbook_bytes([["a", "b"], [1, 2, "stray"]])
        with pytest.raises(FileParseError) as exc:
            read_xlsx(content, max_rows=100)
        assert exc.value.code == "too_many_fields"

    @pytest.mark.parametrize("content", [b"not a zip", b"PK\x03\x04broken"])
    def test_invalid_workbook(self, content: bytes) -> None:
        with pytest.raises(FileParseError) as exc:
            read_xlsx(content, max_rows=100)
        assert exc.value.code == "unreadable_workbook"

    def test_empty_sheet(self) -> None:
        with pytest.raises(FileParseError) as exc:
            read_xlsx(workbook_bytes([]), max_rows=100)
        assert exc.value.code == "missing_header"


class TestCoerceValue:
    def coerce(self, spec_field: str, raw: str, spec=EXPENSES) -> object:  # type: ignore[no-untyped-def]
        return coerce_value(spec.field(spec_field), raw, date_format="DD/MM/YYYY", today=TODAY)

    def test_returns_database_ready_values(self) -> None:
        assert self.coerce("amount", "K 1,234.50") == Decimal("1234.50")
        assert self.coerce("expense_date", "03/11/2026") == date(2026, 11, 3)
        assert self.coerce("category", " Transport ") == "transport"
        assert self.coerce("payment_method", "Mobile Money") == "mobile_money"
        assert self.coerce("payment_method", "") is None  # optional and empty
        assert self.coerce("email", "Orders@Shop.Example", spec=CUSTOMERS) == "orders@shop.example"
        assert self.coerce("payment_terms_days", "30", spec=CUSTOMERS) == 30

    def test_upper_bounds_match_database_precision(self) -> None:
        with pytest.raises(FieldError) as exc:
            self.coerce("amount", "1000000000000")  # exceeds NUMERIC(14,2)
        assert exc.value.code == "out_of_range"
        with pytest.raises(FieldError):
            self.coerce("payment_terms_days", "99999", spec=CUSTOMERS)

    def test_required(self) -> None:
        with pytest.raises(FieldError) as exc:
            self.coerce("amount", "")
        assert exc.value.code == "required"
