import { DataTableDisclosure, MiniTable } from "@/components/charts/data-table-disclosure";
import { EmptyState, ErrorState } from "@/components/feedback";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { OrdersChart, type OrdersDatum } from "@/features/dashboard/components/orders-chart";
import { formatDate, formatDateRange, formatInteger } from "@/lib/format";
import { settle } from "@/lib/settle";
import type { Granularity } from "@/types/api";

/** Shares the revenue-trend request (deduplicated per render) so both charts use the same buckets. */
export async function OrdersPanel({ params, granularity }: { params: DashboardParams; granularity?: Granularity }) {
  const result = await settle(dashboardApi.revenueTrend(params, granularity));
  if (!result.ok) {
    return (
      <Card className="h-full">
        <CardHeader title="Order volume" />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const trend = result.data;
  const data: OrdersDatum[] = trend.points.map((p) => ({
    label: formatDate(p.start, { year: false }),
    range: formatDateRange(p.start, p.end),
    orders: p.orders,
    previousOrders: p.previous_orders,
  }));
  const total = data.reduce((sum, d) => sum + d.orders, 0);
  const previous = data.reduce((sum, d) => sum + d.previousOrders, 0);
  const change = previous ? ((total - previous) / previous) * 100 : null;

  return (
    <Card className="h-full">
      <CardHeader title="Order volume" description={`Completed orders, ${trend.granularity}`} />
      <CardBody>
        {total === 0 && previous === 0 ? (
          <EmptyState title="No orders in this period" />
        ) : (
          <>
            <div className="mb-3">
              <p className="text-2xl font-semibold tracking-tight">{formatInteger(total)}</p>
              <div className="mt-1 flex items-center gap-1.5 text-xs">
                <ChangeIndicator change={change} sentiment={sentimentFor(change, true)} />
                <span className="text-muted-foreground">vs {formatInteger(previous)} orders</span>
              </div>
            </div>
            <OrdersChart data={data} />
            <DataTableDisclosure>
              <MiniTable
                headers={["Period", "Orders", "Previous"]}
                rows={data.map((d) => [d.range, formatInteger(d.orders), formatInteger(d.previousOrders)])}
              />
            </DataTableDisclosure>
          </>
        )}
      </CardBody>
    </Card>
  );
}
