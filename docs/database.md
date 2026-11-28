# Database design

PostgreSQL 16, managed through SQLAlchemy 2 models (`backend/app/models/`) and Alembic
migrations (`backend/migrations/`).

## Conventions

| Convention | Why |
|---|---|
| UUID primary keys (`uuid4`) | Safe to generate anywhere (the seed generates them deterministically), no guessable sequential IDs in URLs. |
| `created_at` / `updated_at` (timestamptz) on every table | Auditing and incremental sync later. |
| Money as `NUMERIC(14,2)` → Python `Decimal` → JSON string | Binary floats cannot represent 0.10 exactly; financial totals must be exact. |
| Enums as `VARCHAR(32)` + `CHECK` constraint (not native PG `ENUM`) | Same integrity, but adding a value later is a simple constraint change. |
| Named constraints via a naming convention | Deterministic, readable names in migrations (`ck_sales_total_non_negative`). |
| `business_id` on every operational table | Multi-tenant from day one; every query is scoped to one business. |

## Entities

```mermaid
erDiagram
    BUSINESS ||--o{ USER : has
    BUSINESS ||--o{ CUSTOMER : has
    BUSINESS ||--o{ SUPPLIER : has
    BUSINESS ||--o{ PRODUCT : sells
    PRODUCT ||--o{ INVENTORY_ITEM : "stocked at"
    SUPPLIER |o--o{ PRODUCT : "preferred supplier"
    CUSTOMER ||--o{ SALE : places
    SALE ||--|{ SALE_ITEM : contains
    PRODUCT ||--o{ SALE_ITEM : "sold as"
    SALE ||--o| INVOICE : "billed by"
    INVOICE ||--o{ PAYMENT : "settled by"
    SALE ||--o{ DELIVERY : "fulfilled by"
    SUPPLIER ||--o{ PURCHASE_ORDER : receives
    PURCHASE_ORDER ||--|{ PURCHASE_ORDER_ITEM : contains
    PRODUCT ||--o{ PURCHASE_ORDER_ITEM : "bought as"
    SUPPLIER |o--o{ EXPENSE : "paid to"
    BUSINESS ||--o{ DATA_IMPORT : uploads
    DATA_IMPORT ||--o{ IMPORT_ERROR : records
    DATA_IMPORT |o--o{ EXPENSE : "source of"
```

| Table | Purpose | Notable constraints |
|---|---|---|
| `businesses` | Tenant; currency, time zone, date format | `slug` unique |
| `users` | People who sign in; scrypt password hash; role (owner, manager, analyst, viewer) | `email` unique |
| `customers` | Trading accounts, credit limit and terms; `data_import_id` if created by an import | unique (`business_id`, `code`); non-negative limit/terms |
| `suppliers` | Stock and service suppliers, lead time | unique (`business_id`, `code`) |
| `products` | Catalogue: current unit cost & price; `data_import_id` if created by an import | unique (`business_id`, `sku`) |
| `inventory_items` | Stock of a product at a location | unique (`product_id`, `location`); qty ≥ 0 |
| `sales` | Customer orders; `total_amount` = Σ line totals | unique sale number; index (`business_id`, `sale_date`) |
| `sale_items` | Lines; `unit_price` charged and `unit_cost` snapshot | qty > 0 |
| `invoices` | One per completed sale; issue & due dates | unique `sale_id`; `due_date ≥ issue_date` |
| `payments` | Money received against an invoice | amount > 0; index (`business_id`, `payment_date`) |
| `deliveries` | Fulfilment, scheduled vs delivered | index (`business_id`, `scheduled_date`) |
| `purchase_orders` / `purchase_order_items` | Stock bought; receiving increases inventory; `paid_date` = supplier paid (unpaid received orders are payables) | index (`business_id`, `received_date`) |
| `expenses` | Operating expenses by category; `payment_method` may be unknown (imported data); `data_import_id` links to the import that created it | amount > 0; indexes by date and category |
| `data_imports` | Uploaded files: status, profile, preview, mapping, SHA-256 fingerprint, processing summary (JSONB) | status/target CHECKs; index on `file_sha256` |
| `user_sessions` | Signed-in sessions: only a SHA-256 hash of the token, expiry, revocation time | unique `token_hash`; cascade with the user |
| `import_errors` | Row-level validation problems (model `ImportRowError` — `ImportError` is a Python built-in) | cascade-deleted with the import |

## Deletion policies

- Deleting a **business** cascades to everything it owns.
- **Customers, products, suppliers** referenced by financial records are `RESTRICT`ed:
  you cannot silently delete history. (Deactivate via `is_active` instead.)
- **Sale items, PO items, import errors** cascade with their parent document.
- Optional references (preferred supplier, expense supplier, uploader, `data_import_id`) are `SET NULL`.
- A **completed import** cannot be deleted through the API: it is the audit trail for the records it wrote.

## Derived, not stored

Payment status, overdue status, stock movement and historical stock levels are calculated
from the underlying records instead of being stored — stored copies drift out of sync.
The one deliberate denormalisation is `sales.total_amount` (and `purchase_orders.total_amount`),
stored to avoid re-aggregating line items for every revenue query; the code that writes
sales keeps it equal to the sum of its lines (verified by `tests/unit/test_simulation.py`).

## Migrations

| Revision | Change |
|---|---|
| `0001` | Initial schema (16 tables) |
| `0002` | Import processing: `data_imports.file_sha256`, `sheet_name`, `duplicate_policy`, `processing_summary`; `data_import_id` on customers and products; `expenses.payment_method` nullable. Its downgrade refuses to run while expenses without a payment method exist, rather than inventing values. |
| `0003` | Authentication: `users.password_hash`, `users.last_login_at`, `user_sessions` table |
| `0004` | Supplier payments: `purchase_orders.paid_date` |

```bash
cd backend
.venv/bin/alembic upgrade head                              # apply
.venv/bin/alembic revision --autogenerate -m "describe change"  # after editing models
```
Always read an autogenerated migration before applying it. The integration test-suite
builds its schema by running all migrations, so a broken migration fails the tests.
