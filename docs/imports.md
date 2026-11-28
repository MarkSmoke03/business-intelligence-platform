# Data imports

How a spreadsheet becomes business records, and the rules that keep that safe.
Code: `backend/app/data_processing/` (reading, validation) and
`backend/app/services/imports.py` + `import_processing.py` (workflow, writing).

## Workflow

| Step | What happens | Writes business data? |
|---|---|---|
| 1. Upload | File stored as uploaded; SHA-256 fingerprint recorded | No |
| 2. Preview | Columns profiled (type, blanks, distinct values, samples); first 20 rows shown | No |
| 3. Validate (file) | Structural checks at upload: readable, header row, no duplicate/blank column names, no values beyond the last column, row limit | No |
| 4. Map columns | User picks the record type and maps columns (suggested from header names); every row is validated | No |
| 5. Confirm | **Dry run** against current data: each valid row is planned as *create*, *update*, *unchanged* or *duplicate* | No |
| 6. Process | The plan is re-computed and applied **in one transaction** | Yes — all or nothing |
| 7. Review | Counts and a per-row outcome list, stored on the import | — |

Statuses: `uploaded` → `validated` / `validation_failed` → `completed`, or `failed` when the
file can't be read at all.

## Supported files

- **CSV** — UTF-8 (with or without BOM) or Windows-1252; comma, semicolon, tab or pipe
  separated (detected automatically).
- **Excel `.xlsx`** — the **first worksheet** is read. Formula cells use the value Excel last
  calculated. Dates and numbers are converted to text the same way a CSV export would show
  them, so both formats validate identically. Binary float noise from Excel
  (1234.5600000000002) is removed. Old `.xls` files are rejected with a clear message.
- Limits: 10 MB, 50,000 rows. Blank rows are skipped; row numbers in messages are the row
  numbers you see in the spreadsheet.
- XML inside `.xlsx` files is parsed with `defusedxml`, which blocks entity-expansion attacks.

## Validation = transformation

`coerce_value()` either returns the exact value that will be stored (a `Decimal`, a `date`, a
normalised choice like `mobile_money`) or raises an error with a message. Validation and
processing both use it, so a row that passed validation is written exactly as validated.

Notable rules: dates are day-first (`DD/MM/YYYY`) or ISO; amounts accept `K`/`ZMW`
prefixes and thousands separators but at most 2 decimal places; amounts must fit the
database column (≤ 999,999,999,999.99); expense dates can't be in the future; codes and
SKUs must be unique within the file (case-insensitive).

## Duplicates

| Record type | A row is a duplicate when… | Options |
|---|---|---|
| Expenses | an existing expense has the same date, category, amount and description | **skip** (default), import anyway |
| Customers | an existing customer has the same code (case-insensitive) | **skip** (default), update |
| Products | an existing product has the same SKU (case-insensitive) | **skip** (default), update |

- **Updates only touch mapped columns, and an empty cell never erases existing data.**
  Blank means "no information", not "delete".
- The code/SKU used for matching is never rewritten (a file's `cus-900` won't change `CUS-900`).
- An update that would change nothing is reported as *unchanged*.
- Identical expense rows *within one file* are all created — they are explicit in the file.
- Uploading a byte-identical file again shows a warning naming the earlier import.

## Safety guarantees

- **One transaction.** If anything fails while writing, nothing is saved.
- **Processed once.** The import row is locked (`SELECT … FOR UPDATE`) during processing, so
  two simultaneous requests cannot import the same file twice; the second is refused.
- **Partial imports need consent.** If some rows failed validation, processing is refused
  unless the user explicitly chooses to skip them.
- **Plan = result.** The preview and the processing step run the same planning code; processing
  re-plans inside its transaction rather than trusting an earlier preview.
- **Lineage.** Created expenses, customers and products store `data_import_id`. A completed
  import can't be deleted because it is the audit trail for the records it wrote.

## Not yet supported

- Undoing ("reverting") a completed import.
- Choosing a worksheet other than the first, or multi-sheet workbooks.
- Importing sales, invoices, payments or stock levels (these need cross-record matching, e.g.
  invoice → customer, and stock adjustments).
- Background processing for very large files (everything runs within the request today;
  fine for the 50,000-row limit).
