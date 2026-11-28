import { CircleX, TriangleAlert } from "lucide-react";

import { CHART_COLORS, ChartLegend } from "@/components/charts/chart-tooltip";
import { DataTableDisclosure, MiniTable } from "@/components/charts/data-table-disclosure";
import { ErrorState } from "@/components/feedback";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { StockStatusBadge } from "@/features/dashboard/components/status-badges";
import { StockMovementChart, type MovementDatum } from "@/features/dashboard/components/stock-movement-chart";
import { formatCompactCurrency, formatCurrency, formatDate, formatDateRange, formatInteger, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";

const MAX_ATTENTION_ROWS = 6;

export async function InventoryPanel({ params }: { params: DashboardParams }) {
  const result = await settle(dashboardApi.inventory(params));
  if (!result.ok) {
    return (
      <Card className="h-full">
        <CardHeader title="Inventory health" />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const inv = result.data;
  const movement: MovementDatum[] = inv.movement.map((m) => ({
    label: formatDate(m.start, { year: false }),
    range: formatDateRange(m.start, m.end),
    inbound: toNumber(m.inbound_value),
    outbound: toNumber(m.outbound_value),
  }));
  const received = movement.reduce((s, m) => s + m.inbound, 0);
  const sold = movement.reduce((s, m) => s + m.outbound, 0);
  const attention = inv.attention_items.slice(0, MAX_ATTENTION_ROWS);
  const hidden = inv.attention_items.length - attention.length;

  return (
    <Card className="h-full">
      <CardHeader title="Inventory health" description={`Stock position as of ${formatDate(inv.as_of)} · movement for the selected period`} />
      <CardBody>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <div>
            <dt className="text-xs text-muted-foreground">Inventory value</dt>
            <dd className="mt-1 text-xl font-semibold tracking-tight">{formatCompactCurrency(inv.total_value)}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Active SKUs</dt>
            <dd className="mt-1 text-xl font-semibold tracking-tight">{formatInteger(inv.total_skus)}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1 text-xs text-muted-foreground">
              <TriangleAlert className="size-3.5 text-status-warning" aria-hidden="true" /> Low stock
            </dt>
            <dd className="mt-1 text-xl font-semibold tracking-tight">{formatInteger(inv.low_stock_count)}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1 text-xs text-muted-foreground">
              <CircleX className="size-3.5 text-status-critical" aria-hidden="true" /> Out of stock
            </dt>
            <dd className="mt-1 text-xl font-semibold tracking-tight">{formatInteger(inv.out_of_stock_count)}</dd>
          </div>
        </dl>

        <div className="mt-6 mb-2 flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-xs font-medium text-muted-foreground">Stock movement (value at cost, {inv.movement_granularity})</h3>
          <ChartLegend
            items={[
              { key: "in", color: CHART_COLORS.primary, label: "Received", value: formatCompactCurrency(received), shape: "square" },
              { key: "out", color: CHART_COLORS.secondary, label: "Sold", value: formatCompactCurrency(sold), shape: "square" },
            ]}
          />
        </div>
        <StockMovementChart data={movement} />
        <DataTableDisclosure>
          <MiniTable
            headers={["Period", "Received", "Sold (at cost)"]}
            rows={movement.map((m) => [m.range, formatCurrency(m.inbound), formatCurrency(m.outbound)])}
          />
        </DataTableDisclosure>

        <h3 className="mt-6 mb-1 text-xs font-medium text-muted-foreground">Needs attention</h3>
        {attention.length === 0 ? (
          <p className="text-xs text-muted-foreground">All products are above their reorder level.</p>
        ) : (
          <ul className="divide-y divide-border">
            {attention.map((item) => (
              <li key={item.product_id} className="flex items-center justify-between gap-3 py-2 text-sm">
                <div className="min-w-0">
                  <p className="truncate font-medium">{item.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatInteger(item.quantity_on_hand)} on hand · reorder at {formatInteger(item.reorder_level)}
                    {item.days_of_cover !== null && item.quantity_on_hand > 0 ? ` · ~${item.days_of_cover} days of cover` : ""}
                    {item.on_order_quantity > 0 ? ` · ${formatInteger(item.on_order_quantity)} on order` : ""}
                  </p>
                </div>
                <StockStatusBadge status={item.stock_status} />
              </li>
            ))}
          </ul>
        )}
        {hidden > 0 ? <p className="mt-1 text-xs text-muted-foreground">+{hidden} more below reorder level</p> : null}
      </CardBody>
    </Card>
  );
}
