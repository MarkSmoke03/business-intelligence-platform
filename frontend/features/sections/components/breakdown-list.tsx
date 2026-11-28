import { EmptyState } from "@/components/feedback";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { BarMeter } from "@/features/dashboard/components/bar-meter";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { formatCompactCurrency, formatCurrency, formatPercent, toNumber } from "@/lib/format";
import type { BreakdownRow } from "@/types/api";

/** Revenue split by one dimension: single-hue bars, value, share and change vs previous. */
export function BreakdownCard({ title, description, rows }: { title: string; description?: string; rows: BreakdownRow[] }) {
  const max = Math.max(0, ...rows.map((r) => toNumber(r.revenue)));
  return (
    <Card className="h-full">
      <CardHeader title={title} description={description} />
      <CardBody>
        {rows.length === 0 ? (
          <EmptyState title="No sales in this period" />
        ) : (
          <ul className="flex flex-col gap-3">
            {rows.map((row) => (
              <li key={row.key}>
                <div className="mb-1.5 flex items-baseline justify-between gap-3 text-xs">
                  <span className="truncate font-medium text-foreground">{row.label}</span>
                  <span className="flex shrink-0 items-baseline gap-2">
                    <span className="tabular font-medium">{formatCompactCurrency(row.revenue)}</span>
                    <span className="tabular w-10 text-right text-subtle-foreground">{formatPercent(row.share_pct)}</span>
                    <ChangeIndicator change={row.change_pct} sentiment={sentimentFor(row.change_pct, true)} className="w-16 justify-end" />
                  </span>
                </div>
                <BarMeter value={toNumber(row.revenue)} max={max} label={`${row.label}: ${formatCurrency(row.revenue)}`} />
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}
