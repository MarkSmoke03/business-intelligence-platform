/**
 * Types mirroring the FastAPI response schemas (backend/app/schemas).
 * Money values arrive as decimal strings ("12345.60") to avoid floating-point loss;
 * convert with `toNumber` only for display and charting.
 *
 * Kept in sync by hand for now — see PROJECT_STATUS.md (generate from OpenAPI later).
 */

export type Money = string;
export type ISODate = string;

export type DateRange = { start: ISODate; end: ISODate; days: number };
export type Period = { preset: PeriodPreset | null; current: DateRange; previous: DateRange };
export type PeriodPreset = "7d" | "30d" | "90d" | "12m" | "ytd";

export type ApiErrorBody = {
  error: { code: string; message: string; details?: unknown };
};

// --- Businesses & session ---------------------------------------------------------------

export type Business = {
  id: string;
  name: string;
  slug: string;
  industry: string;
  city: string;
  country_code: string;
  currency_code: string;
  timezone: string;
  date_format: string;
  fiscal_year_start_month: number;
};

export type UserRole = "owner" | "manager" | "analyst" | "viewer";

export type SessionInfo = {
  auth_mode: "demo";
  user: {
    id: string;
    business_id: string;
    email: string;
    full_name: string;
    job_title: string | null;
    role: UserRole;
  };
};

export type Health = {
  status: "ok" | "degraded";
  version: string;
  environment: string;
  database: { status: "ok" | "unavailable"; latency_ms: number | null; migration_revision: string | null };
};

// --- Dashboard ---------------------------------------------------------------------------

export type Direction = "up" | "down" | "flat";
export type Sentiment = "positive" | "negative" | "neutral";
export type KpiKey = "revenue" | "expenses" | "net_profit" | "receivables" | "inventory_value" | "orders";

export type Kpi = {
  key: KpiKey;
  label: string;
  format: "currency" | "count";
  value: Money;
  previous_value: Money;
  change_pct: number | null;
  direction: Direction;
  sentiment: Sentiment;
  context: string;
  definition: string;
};

export type KpisResponse = { period: Period; kpis: Kpi[] };

export type Granularity = "daily" | "weekly" | "monthly";

export type TrendPoint = {
  start: ISODate;
  end: ISODate;
  days: number;
  /** Shorter than a full week/month (period edges). Both periods share the same shape. */
  is_partial: boolean;
  revenue: Money;
  previous_revenue: Money;
  orders: number;
  previous_orders: number;
};

export type RevenueTrendResponse = {
  period: Period;
  granularity: Granularity;
  available_granularities: Granularity[];
  total_revenue: Money;
  previous_total_revenue: Money;
  points: TrendPoint[];
};

export type ExpenseCategory =
  | "transport"
  | "salaries"
  | "utilities"
  | "procurement"
  | "rent"
  | "marketing"
  | "other";

export type ExpenseCategoryBreakdown = {
  category: ExpenseCategory;
  amount: Money;
  previous_amount: Money;
  share_pct: number | null;
  change_pct: number | null;
};

export type ExpenseBreakdownResponse = {
  period: Period;
  total: Money;
  previous_total: Money;
  categories: ExpenseCategoryBreakdown[];
};

export type StockStatus = "in_stock" | "low_stock" | "out_of_stock";

export type ProductPerformance = {
  product_id: string;
  sku: string;
  name: string;
  category: string;
  unit_of_measure: string;
  units_sold: number;
  revenue: Money;
  previous_revenue: Money;
  change_pct: number | null;
  gross_margin_pct: number | null;
  share_pct: number | null;
  stock_status: StockStatus;
};

export type TopProductsResponse = { period: Period; total_revenue: Money; products: ProductPerformance[] };

export type AgeingBucket = "0-30" | "31-60" | "61-90" | "90+";

export type ReceivablesResponse = {
  as_of: ISODate;
  total_outstanding: Money;
  current_amount: Money;
  current_count: number;
  overdue_amount: Money;
  overdue_count: number;
  ageing: { bucket: AgeingBucket; amount: Money; invoice_count: number }[];
  top_overdue_customers: {
    customer_id: string;
    customer_name: string;
    outstanding: Money;
    overdue: Money;
    oldest_invoice_age_days: number;
    open_invoice_count: number;
  }[];
};

export type AttentionItem = {
  product_id: string;
  sku: string;
  name: string;
  quantity_on_hand: number;
  reorder_level: number;
  unit_of_measure: string;
  stock_status: StockStatus;
  avg_daily_units_sold: number;
  days_of_cover: number | null;
  on_order_quantity: number;
};

export type InventoryHealthResponse = {
  period: Period;
  as_of: ISODate;
  total_skus: number;
  total_units: number;
  total_value: Money;
  low_stock_count: number;
  out_of_stock_count: number;
  movement_granularity: Granularity;
  movement: { start: ISODate; end: ISODate; inbound_value: Money; outbound_value: Money }[];
  attention_items: AttentionItem[];
};

export type TransactionStatus = "paid" | "partially_paid" | "unpaid" | "overdue" | "cancelled";

export type Transaction = {
  sale_id: string;
  sale_number: string;
  sale_date: ISODate;
  customer_name: string;
  product_summary: string;
  item_count: number;
  amount: Money;
  amount_paid: Money;
  status: TransactionStatus;
};

export type PageMeta = { page: number; page_size: number; total_items: number; total_pages: number };

export type TransactionsResponse = { period: Period; meta: PageMeta; items: Transaction[] };

export type Alert = {
  key: string;
  severity: "critical" | "warning" | "info";
  title: string;
  message: string;
  href: string;
};

export type AlertsResponse = { as_of: ISODate; alerts: Alert[] };

// --- Imports -----------------------------------------------------------------------------

export type ImportStatus =
  | "uploaded"
  | "validated"
  | "validation_failed"
  | "processing"
  | "completed"
  | "failed";

export type ImportTarget = "expenses" | "customers" | "products";

export type ColumnProfile = {
  name: string;
  inferred_type: "empty" | "integer" | "decimal" | "date" | "text";
  empty_count: number;
  unique_count: number;
  sample_values: string[];
};

export type ImportRowError = {
  row_number: number | null;
  column_name: string | null;
  error_code: string;
  message: string;
  raw_value: string | null;
};

export type DuplicatePolicy = "skip" | "update" | "import_anyway";
export type PlanAction = "create" | "update" | "unchanged" | "skip_duplicate";
export type ActionCounts = Record<PlanAction, number>;

export type RowOutcome = {
  row_number: number;
  action: PlanAction;
  label: string;
  matches_existing: boolean;
  changes: string[];
  record_id: string | null;
};

/** Dry run: what processing would do right now. */
export type ImportPlan = {
  target: ImportTarget;
  duplicate_policy: DuplicatePolicy;
  counts: ActionCounts;
  skipped_invalid_rows: number;
  rows: RowOutcome[];
  rows_truncated: boolean;
};

export type ProcessingSummary = {
  target: ImportTarget;
  duplicate_policy: DuplicatePolicy;
  counts: ActionCounts;
  skipped_invalid_rows: number;
  outcomes: RowOutcome[];
  outcomes_truncated: boolean;
};

export type DataImportSummary = {
  id: string;
  original_filename: string;
  file_format: string;
  file_size_bytes: number;
  status: ImportStatus;
  target_entity: ImportTarget | null;
  total_rows: number;
  valid_rows: number | null;
  invalid_rows: number | null;
  error_count: number;
  failure_reason: string | null;
  created_at: string;
  validated_at: string | null;
  processed_at: string | null;
  result_counts: ActionCounts | null;
};

export type DataImportDetail = DataImportSummary & {
  encoding: string | null;
  delimiter: string | null;
  sheet_name: string | null;
  detected_columns: ColumnProfile[];
  preview_rows: Record<string, string>[];
  column_mapping: Record<string, string> | null;
  suggested_mappings: Partial<Record<ImportTarget, Record<string, string>>>;
  errors: ImportRowError[];
  errors_truncated: boolean;
  /** Another import of byte-for-byte the same file. */
  duplicate_of: {
    id: string;
    original_filename: string;
    status: ImportStatus;
    created_at: string;
    processed_at: string | null;
  } | null;
  processing_summary: ProcessingSummary | null;
};

export type ImportTargetField = {
  name: string;
  label: string;
  type: string;
  required: boolean;
  description: string;
  choices: string[];
  unique: boolean;
};

export type ImportTargetSpec = {
  target: ImportTarget;
  label: string;
  description: string;
  duplicate_rule: string;
  duplicate_policies: DuplicatePolicy[];
  fields: ImportTargetField[];
};
