# Metric definitions

Every number on the dashboard is calculated by the API from database records. This page
is the contract for what each number means. Implementation: `backend/app/services/analytics/`
(SQL aggregation) and `backend/app/domain/` (pure calculations, unit-tested).

## Periods

- A **period** is an inclusive date range. Presets end *today* in the business's time zone
  (`Africa/Lusaka`): 7d, 30d, 90d, 12m (365 days), ytd.
- The **previous period** is the range of equal length immediately before it
  (1–30 Nov → 2–31 Oct). Equal lengths keep totals comparable.
- **Percentage change** = (current − previous) / |previous| × 100, rounded half-up to 1 dp.
  It is *undefined* (shown as "No prior data") when the previous value is zero.
- **Sentiment** (green/red) depends on the metric: revenue up is good, expenses up is bad,
  inventory value is neutral. Changes under ±0.5% count as flat.

## KPIs

| Metric | Definition |
|---|---|
| Total Revenue | Σ `sales.total_amount` for **completed** sales dated in the period. Cancelled sales are excluded. VAT is not modelled (see known issues). |
| Total Expenses | Σ `expenses.amount` dated in the period. Operating expenses only — **excludes cost of goods sold**. |
| Cost of goods sold (COGS) | Σ `sale_items.quantity × sale_items.unit_cost` for completed sales in the period. `unit_cost` is captured at the time of sale, so later cost changes do not rewrite history. |
| Net Profit | Revenue − COGS − operating expenses. Net margin = net profit / revenue. |
| Outstanding Receivables | At the **end** of the period: Σ (invoice total − payments dated on or before that day) over issued invoices dated on or before that day. Negative balances (overpayments) count as zero. |
| Inventory Value | Stock on hand × **current** product unit cost, at the end of the period. Past quantities are reconstructed: `on_hand_then = on_hand_now − units received since + units sold since`. |
| Total Orders | Count of completed sales in the period. Average order value = revenue / orders. |

### Why inventory purchases are not "expenses"

Buying stock converts cash into inventory; it becomes a cost only when the stock is sold
(COGS). Counting purchase orders as expenses *and* subtracting COGS would count the same
money twice. The **Procurement** expense category therefore holds procurement *overheads*
(inbound freight, clearing, handling) — not the stock itself.

## Receivables ageing

- **Current vs overdue** is decided by the invoice **due date**: overdue when the due date
  is before the as-of date and a balance remains. An invoice due *today* is not overdue.
- **Ageing buckets** use invoice age = days since the **issue date**:
  0–30, 31–60, 61–90, 90+ (upper bounds inclusive: day 30 → 0–30, day 31 → 31–60).

## Inventory health

- **Out of stock**: quantity on hand = 0. **Low stock**: 0 < quantity ≤ reorder level.
- **Days of cover** = on hand / average daily units sold over the last 30 days.
- **Stock movement** (chart) is shown in *value at cost*, not units: units of different
  products (bags, bottles, cartons) cannot be meaningfully added together.
  Received = Σ purchase-order line totals by receipt date; Sold = COGS by sale date.

## Revenue trend buckets

- Daily: one bucket per day. Weekly: 7-day chunks counted from the period start.
  Monthly: calendar months, clipped to the period.
- Each bucket is compared with the *same slice* of the previous period (shifted back by
  the period length), so bucket N lines up with bucket N.
- Buckets shorter than a full week/month (period edges) are flagged `is_partial` and marked
  with `*` in the chart.

## Sales page

- **Breakdowns** (category, customer type, province): completed-sales revenue in the period
  vs the previous period; share = part ÷ total revenue.
- **Delivery performance** covers deliveries *scheduled* in the period. A delivery is
  *on time* if delivered on or before its scheduled date, *late* if delivered after it,
  *delayed* if the date has passed without delivery, *pending* if not yet due.
  On-time rate = on time ÷ (on time + late + delayed + failed).

## Finance page

- **Profit and loss** by calendar month, using the definitions above.
- **Cash flow** uses actual money movements: *in* = customer payments by payment date;
  *out* = supplier payments by `purchase_orders.paid_date` + operating expenses by expense date
  (expenses are assumed to be paid when incurred).
- **DSO** (days sales outstanding) = receivables at period end ÷ revenue of the 90 days ending
  then × 90. "How many days of sales are still unpaid."
- **Payables** at period end: purchase orders received but not yet paid. *Overdue* when the
  supplier's payment terms (days after receipt) have passed. *Committed* = ordered, not yet
  received.

## Inventory page

- **Days of cover** = on hand ÷ average daily units sold in the last 30 days.
- **Slow-moving**: in stock and either no sales in 30 days or more than 90 days of cover.
- **Supplier on-time rate**: orders received on or before their expected date ÷ orders received
  in the period.

## Customers

- **Average days to pay** = amount-weighted mean of (payment date − invoice issue date) over
  payments received in the last 365 days. Weighting stops one small slow invoice from
  dominating.
- **Credit used** = outstanding balance ÷ credit limit (over 100% = over the limit).

## Transaction status

Derived at request time from invoices and payments (never stored, so it cannot drift):
`cancelled` → `paid` (payments ≥ total) → `partially_paid` → `overdue` (past due date) →
`unpaid` (awaiting payment, not yet due).
