import { CircleAlert, Clock, Landmark, Wallet } from "lucide-react";

import { CHART_COLORS, ChartLegend } from "@/components/charts/chart-tooltip";
import { ColumnChart } from "@/components/charts/column-chart";
import { DataTableDisclosure, MiniTable } from "@/components/charts/data-table-disclosure";
import { ErrorState } from "@/components/feedback";
import { StatGrid, StatTile } from "@/components/stat-tile";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { sectionsApi } from "@/features/sections/api";
import { formatCompactCurrency, formatCurrency, formatDate, formatInteger, formatPercent, titleCase, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";
import { cn } from "@/lib/utils";
import type { ExpenseCategory, PeriodPreset } from "@/types/api";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const CATEGORIES: ExpenseCategory[] = ["salaries", "transport", "procurement", "rent", "utilities", "marketing", "other"];

function monthLabel(iso: string, partial: boolean): string {
  const [y, m] = iso.split("-").map(Number);
  return `${MONTHS[(m ?? 1) - 1]} ${String(y).slice(2)}${partial ? "*" : ""}`;
}

function Money({ value, strong }: { value: string; strong?: boolean }) {
  const n = toNumber(value);
  return <span className={cn("tabular", n < 0 && "text-negative", strong && "font-medium")}>{formatCurrency(n, { decimals: false })}</span>;
}

export async function FinanceSections({ businessId, period }: { businessId: string; period: PeriodPreset }) {
  const result = await settle(sectionsApi.finance(businessId, period));
  if (!result.ok) {
    return (
      <Card>
        <ErrorState title="Finance could not be loaded" message={result.error.message} />
      </Card>
    );
  }
  const f = result.data;
  const total = f.profit_and_loss_total;
  const netCash = f.cash_flow.reduce((sum, r) => sum + toNumber(r.net_cash_flow), 0);
  const cashIn = f.cash_flow.reduce((sum, r) => sum + toNumber(r.cash_in), 0);
  const cashOut = f.cash_flow.reduce((sum, r) => sum + toNumber(r.paid_to_suppliers) + toNumber(r.paid_expenses), 0);
  const hasPartial = f.profit_and_loss.some((r) => r.is_partial);
  const grossMargin = toNumber(total.revenue) ? (toNumber(total.gross_profit) / toNumber(total.revenue)) * 100 : null;

  const pnlChart = f.profit_and_loss.map((r) => ({
    label: monthLabel(r.start, r.is_partial),
    title: `${monthLabel(r.start, false)}${r.is_partial ? " (partial)" : ""}`,
    net: toNumber(r.net_profit),
  }));
  const cashChart = f.cash_flow.map((r) => ({
    label: monthLabel(r.start, r.is_partial),
    title: `${monthLabel(r.start, false)}${r.is_partial ? " (partial)" : ""}`,
    in: toNumber(r.cash_in),
    out: toNumber(r.paid_to_suppliers) + toNumber(r.paid_expenses),
  }));

  return (
    <>
      <StatGrid>
        <StatTile
          label="Net profit"
          value={<Money value={total.net_profit} />}
          detail={`Net margin ${formatPercent(total.net_margin_pct)}`}
        />
        <StatTile label="Gross profit" value={formatCompactCurrency(total.gross_profit)} detail={`Gross margin ${formatPercent(grossMargin)}`} />
        <StatTile
          label="Net cash flow"
          icon={<Wallet className="size-3.5" aria-hidden="true" />}
          value={<Money value={String(netCash)} />}
          detail={`In ${formatCompactCurrency(cashIn)} · out ${formatCompactCurrency(cashOut)}`}
        />
        <StatTile
          label="Receivables"
          icon={<Clock className="size-3.5" aria-hidden="true" />}
          value={formatCompactCurrency(f.receivables.outstanding)}
          detail={`DSO ${f.receivables.dso_days ?? "—"} days · ${formatCompactCurrency(f.receivables.overdue)} overdue`}
        />
        <StatTile
          label="Payables"
          icon={<Landmark className="size-3.5" aria-hidden="true" />}
          value={formatCompactCurrency(f.payables.outstanding)}
          detail={`${formatCompactCurrency(f.payables.overdue)} overdue · ${formatCompactCurrency(f.payables.committed)} on order`}
        />
      </StatGrid>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader title="Net profit by month" description="Revenue − cost of goods sold − operating expenses" />
          <CardBody>
            <ColumnChart data={pnlChart} series={[{ key: "net", label: "Net profit", color: CHART_COLORS.primary }]} />
            {hasPartial ? <p className="mt-2 text-[11px] text-subtle-foreground">* Partial month at the edge of the period.</p> : null}
          </CardBody>
        </Card>
        <Card>
          <CardHeader
            title="Cash flow by month"
            description="Money actually received and paid"
            action={
              <ChartLegend
                items={[
                  { key: "in", color: CHART_COLORS.primary, label: "In", value: formatCompactCurrency(cashIn), shape: "square" },
                  { key: "out", color: CHART_COLORS.secondary, label: "Out", value: formatCompactCurrency(cashOut), shape: "square" },
                ]}
              />
            }
          />
          <CardBody>
            <ColumnChart
              data={cashChart}
              series={[
                { key: "in", label: "Cash in (customer payments)", color: CHART_COLORS.primary },
                { key: "out", label: "Cash out (suppliers + expenses)", color: CHART_COLORS.secondary },
              ]}
            />
            <DataTableDisclosure>
              <MiniTable
                headers={["Month", "In", "To suppliers", "Expenses", "Net"]}
                rows={f.cash_flow.map((r) => [
                  monthLabel(r.start, r.is_partial),
                  formatCurrency(r.cash_in, { decimals: false }),
                  formatCurrency(r.paid_to_suppliers, { decimals: false }),
                  formatCurrency(r.paid_expenses, { decimals: false }),
                  <Money key="n" value={r.net_cash_flow} />,
                ])}
              />
            </DataTableDisclosure>
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Profit and loss" description="By calendar month" />
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-border text-xs text-muted-foreground">
              <tr>
                {["Month", "Revenue", "Cost of goods sold", "Gross profit", "Operating expenses", "Net profit", "Margin"].map((h, i) => (
                  <th key={h} className={cn("h-9 px-3 font-medium whitespace-nowrap", i === 0 ? "pl-5 text-left" : "text-right", i === 6 && "pr-5")}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {[...f.profit_and_loss, { ...total, is_partial: false }].map((r, i, rows) => {
                const isTotal = i === rows.length - 1;
                return (
                  <tr key={isTotal ? "total" : r.start} className={isTotal ? "bg-surface-muted font-medium" : undefined}>
                    <td className="px-3 py-2 pl-5 whitespace-nowrap">{isTotal ? "Total" : monthLabel(r.start, r.is_partial)}</td>
                    <td className="px-3 py-2 text-right"><Money value={r.revenue} /></td>
                    <td className="px-3 py-2 text-right text-muted-foreground"><Money value={r.cost_of_goods_sold} /></td>
                    <td className="px-3 py-2 text-right"><Money value={r.gross_profit} /></td>
                    <td className="px-3 py-2 text-right text-muted-foreground"><Money value={r.operating_expenses} /></td>
                    <td className="px-3 py-2 text-right"><Money value={r.net_profit} strong /></td>
                    <td className="tabular px-3 py-2 pr-5 text-right">{formatPercent(r.net_margin_pct)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader title="Payables" description={`Owed to suppliers as of ${formatDate(f.payables.as_of)}`} />
          <CardBody>
            {f.payables.suppliers.length === 0 ? (
              <p className="text-sm text-muted-foreground">No unpaid supplier orders.</p>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {f.payables.suppliers.map((s) => (
                  <li key={s.supplier_id} className="flex items-center justify-between gap-3 py-2">
                    <div className="min-w-0">
                      <p className="truncate font-medium">{s.name}</p>
                      <p className="text-xs text-muted-foreground">
                        {formatInteger(s.open_orders)} unpaid order{s.open_orders === 1 ? "" : "s"} · oldest received {s.oldest_days} days ago
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="tabular font-medium">{formatCompactCurrency(s.outstanding)}</p>
                      {toNumber(s.overdue) > 0 ? (
                        <p className="tabular flex items-center justify-end gap-1 text-xs text-negative">
                          <CircleAlert className="size-3" aria-hidden="true" />
                          {formatCompactCurrency(s.overdue)} overdue
                        </p>
                      ) : (
                        <p className="text-xs text-muted-foreground">Within terms</p>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Expenses by month" description="Operating expenses by category" />
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="border-b border-border text-muted-foreground">
                <tr>
                  <th className="h-8 px-3 pl-5 text-left font-medium">Category</th>
                  {f.expenses_by_month.map((m) => (
                    <th key={m.start} className="px-2 text-right font-medium whitespace-nowrap">{monthLabel(m.start, m.is_partial)}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {CATEGORIES.map((c) => (
                  <tr key={c}>
                    <td className="px-3 py-1.5 pl-5">{titleCase(c)}</td>
                    {f.expenses_by_month.map((m) => (
                      <td key={m.start} className="tabular px-2 py-1.5 text-right text-muted-foreground">
                        {toNumber(m.amounts[c]) ? formatCompactCurrency(m.amounts[c]) : "—"}
                      </td>
                    ))}
                  </tr>
                ))}
                <tr className="bg-surface-muted font-medium">
                  <td className="px-3 py-1.5 pl-5">Total</td>
                  {f.expenses_by_month.map((m) => (
                    <td key={m.start} className="tabular px-2 py-1.5 text-right">{formatCompactCurrency(m.total)}</td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
