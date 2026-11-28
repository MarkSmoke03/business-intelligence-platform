from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.data_processing import parsers
from app.data_processing.inference import infer_type
from app.data_processing.readers import FileParseError, detect_format, read_csv
from app.data_processing.targets import CUSTOMERS, EXPENSES, suggest_mapping
from app.data_processing.validation import check_mapping, validate_table

FIXTURES = Path(__file__).parents[1] / "fixtures"
TODAY = date(2026, 11, 27)
EXPENSE_MAPPING = {
    "expense_date": "Date",
    "category": "Category",
    "description": "Description",
    "amount": "Amount (ZMW)",
    "payment_method": "Payment Method",
    "reference": "Reference",
}


def load(name: str):  # type: ignore[no-untyped-def]
    return read_csv((FIXTURES / name).read_bytes(), max_rows=1000)


class TestParsers:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [("1,234.50", "1234.50"), ("K 950.50", "950.50"), ("ZMW1200", "1200"), ("-320", "-320")],
    )
    def test_decimal(self, raw: str, expected: str) -> None:
        assert parsers.parse_decimal(raw) == Decimal(expected)

    @pytest.mark.parametrize("raw", ["twelve", "1.2.3", "100.505", "NaN", "Infinity"])
    def test_decimal_rejects(self, raw: str) -> None:
        with pytest.raises(ValueError):
            parsers.parse_decimal(raw)

    def test_dates_are_day_first_by_default(self) -> None:
        assert parsers.parse_date("03/11/2026") == date(2026, 11, 3)
        assert parsers.parse_date("2026-11-03") == date(2026, 11, 3)
        with pytest.raises(ValueError):
            parsers.parse_date("31/11/2026")  # November has 30 days
        with pytest.raises(ValueError):
            parsers.parse_date("11/31/2026")  # US-style is not accepted for DD/MM/YYYY

    def test_choice_normalisation(self) -> None:
        assert parsers.normalise_choice(" Mobile Money ") == "mobile_money"
        assert parsers.normalise_choice("bank-transfer") == "bank_transfer"


class TestReader:
    def test_reads_valid_file_with_line_numbers(self) -> None:
        table = load("expenses_valid.csv")
        assert table.row_count == 5
        assert table.columns[3] == "Amount (ZMW)"
        assert list(table.frame.index) == [2, 3, 4, 5, 6]  # spreadsheet rows

    def test_detects_semicolon_delimiter(self) -> None:
        assert load("customers_duplicates.csv").delimiter == ";"

    @pytest.mark.parametrize(
        ("name", "code"),
        [
            ("malformed_empty.csv", "empty_file"),
            ("malformed_header_only.csv", "no_data_rows"),
            ("malformed_duplicate_headers.csv", "duplicate_column_name"),
            ("malformed_ragged.csv", "too_many_fields"),
        ],
    )
    def test_structural_errors(self, name: str, code: str) -> None:
        with pytest.raises(FileParseError) as exc:
            load(name)
        assert exc.value.code == code

    def test_row_limit(self) -> None:
        content = b"a,b\n" + b"1,2\n" * 11
        with pytest.raises(FileParseError) as exc:
            read_csv(content, max_rows=10)
        assert exc.value.code == "too_many_rows"

    def test_blank_lines_skipped_but_counted(self) -> None:
        table = read_csv(b"a,b\n1,2\n\n3,4\n", max_rows=10)
        assert list(table.frame.index) == [2, 4]

    def test_short_rows_padded(self) -> None:
        table = read_csv(b"a,b,c\n1,2\n", max_rows=10)
        assert table.frame.iloc[0].tolist() == ["1", "2", ""]

    def test_windows_1252_encoding(self) -> None:
        table = read_csv("name,city\nCafé Lusaka,Lusaka\n".encode("cp1252"), max_rows=10)
        assert table.encoding == "cp1252"
        assert table.frame.iloc[0, 0] == "Café Lusaka"

    def test_formats(self) -> None:
        assert detect_format("ledger.CSV") == "csv"
        assert detect_format("ledger.xlsx") == "xlsx"
        with pytest.raises(FileParseError, match=r"\(.xls\) format is not supported"):
            detect_format("ledger.xls")
        with pytest.raises(FileParseError):
            detect_format("ledger.pdf")

    def test_trailing_empty_fields_allowed_but_extra_values_rejected(self) -> None:
        table = read_csv(b"a,b\n1,2,\n3,4,,\n", max_rows=10)
        assert table.frame.values.tolist() == [["1", "2"], ["3", "4"]]
        with pytest.raises(FileParseError) as exc:
            read_csv(b"a,b\n1,2,oops\n", max_rows=10)
        assert exc.value.code == "too_many_fields"

    def test_leading_blank_lines_before_header(self) -> None:
        table = read_csv(b"\n\na,b\n1,2\n", max_rows=10)
        assert table.columns == ["a", "b"]
        assert list(table.frame.index) == [4]


class TestInference:
    def test_types(self) -> None:
        assert infer_type(["1", "2", ""]) == "integer"
        assert infer_type(["1,200.50", "K 30"]) == "decimal"
        assert infer_type(["03/11/2026", "2026-11-05"]) == "date"
        assert infer_type(["Transport", "Rent"]) == "text"
        assert infer_type(["", ""]) == "empty"


class TestValidation:
    def test_valid_file_passes(self) -> None:
        report = validate_table(
            load("expenses_valid.csv").frame,
            EXPENSES,
            EXPENSE_MAPPING,
            date_format="DD/MM/YYYY",
            today=TODAY,
        )
        assert report.is_valid
        assert (report.valid_rows, report.invalid_rows) == (5, 0)

    def test_invalid_file_reports_each_problem_on_the_right_row(self) -> None:
        report = validate_table(
            load("expenses_invalid.csv").frame,
            EXPENSES,
            EXPENSE_MAPPING,
            date_format="DD/MM/YYYY",
            today=TODAY,
        )
        found = {(i.row_number, i.column_name, i.error_code) for i in report.issues}
        assert found == {
            (2, "Date", "invalid_date"),
            (3, "Category", "invalid_choice"),
            (4, "Description", "required"),
            (5, "Amount (ZMW)", "out_of_range"),
            (6, "Amount (ZMW)", "invalid_decimal"),
            (7, "Amount (ZMW)", "invalid_decimal"),
            (8, "Payment Method", "invalid_choice"),
            (9, "Date", "date_in_future"),
        }
        assert (report.total_rows, report.valid_rows, report.invalid_rows) == (9, 1, 8)

    def test_duplicates_types_and_emails(self) -> None:
        table = load("customers_duplicates.csv")
        mapping = suggest_mapping(CUSTOMERS, table.columns)
        report = validate_table(
            table.frame, CUSTOMERS, mapping, date_format="DD/MM/YYYY", today=TODAY
        )
        found = {(i.row_number, i.error_code) for i in report.issues}
        assert found == {
            (3, "invalid_email"),
            (4, "duplicate_value"),  # 'cus-900' duplicates 'CUS-900' (case-insensitive)
            (5, "required"),  # missing customer type
            (6, "invalid_integer"),  # 'thirty' payment terms
        }

    def test_unmapped_required_field_blocks_validation(self) -> None:
        mapping = {k: v for k, v in EXPENSE_MAPPING.items() if k != "amount"}
        report = validate_table(
            load("expenses_valid.csv").frame,
            EXPENSES,
            mapping,
            date_format="DD/MM/YYYY",
            today=TODAY,
        )
        assert [i.error_code for i in report.issues] == ["required_field_unmapped"]
        assert report.valid_rows == 0

    def test_mapping_checks(self) -> None:
        issues = check_mapping(
            EXPENSES,
            {**EXPENSE_MAPPING, "reference": "Date", "bogus": "Nope"},
            ["Date", "Category", "Description", "Amount (ZMW)", "Payment Method"],
        )
        codes = sorted(i.error_code for i in issues)
        assert codes == ["column_mapped_twice", "unknown_column", "unknown_field"]


def test_suggest_mapping_matches_aliases() -> None:
    columns = ["Txn Date", "Expense Type", "Narration", "Value", "Paid By"]
    assert suggest_mapping(EXPENSES, columns) == {
        "expense_date": "Txn Date",
        "category": "Expense Type",
        "description": "Narration",
        "amount": "Value",
        "payment_method": "Paid By",
    }
