import { ChartLegend, CHART_COLORS } from "@/components/charts/chart-tooltip";
import { DataTableDisclosure, MiniTable } from "@/components/charts/data-table-disclosure";
import { EmptyState, ErrorState } from "@/components/feedback";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { GranularityToggle } from "@/features/dashboard/components/granularity-toggle";
import { RevenueChart, type RevenueDatum } from "@/features/dashboard/components/revenue-chart";
import { shiftIsoDate } from "@/lib/dates";
import { formatCurrency, formatDate, formatDateRange, formatInteger, toNumber } from "@/lib/format";
import { comparisonLabel } from "@/lib/period";
import { settle } from "@/lib/settle";
import type { Granularity, TrendPoint } from "@/types/api";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function axisLabel(point: TrendPoint, granularity: Granularity): string {
  let label = formatDate(point.start, { year: false });
  if (granularity === "monthly") {
    const [y, m] = point.start.split("-").map(Number);
    label = `${MONTHS[(m ?? 1) - 1]} ${String(y).slice(2)}`;
  }
  return point.is_partial ? `${label}*` : label;
}

export async function RevenuePanel({ params, granularity }: { params: DashboardParams; granularity?: Granularity }) {
  const result = await settle(dashboardApi.revenueTrend(params, granularity));
  if (!result.ok) {
    return (
      <Card>
        <CardHeader title="Revenue" />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const trend = result.data;
  const shift = -trend.period.current.days;
  const data: RevenueDatum[] = trend.points.map((p) => ({
    label: axisLabel(p, trend.granularity),
    range: formatDateRange(p.start, p.end),
    partialDays: p.is_partial ? p.days : null,
    previousRange: formatDateRange(shiftIsoDate(p.start, shift), shiftIsoDate(p.end, shift)),
    revenue: toNumber(p.revenue),
    previous: toNumber(p.previous_revenue),
    orders: p.orders,
    previousOrders: p.previous_orders,
  }));
  const total = toNumber(trend.total_revenue);
  const previous = toNumber(trend.previous_total_revenue);
  const change = previous ? ((total - previous) / Math.abs(previous)) * 100 : null;
  const hasData = total > 0 || previous > 0;

  return (
    <Card className="h-full">
      <CardHeader
        title="Revenue"
        description={`Completed sales, ${trend.granularity} · compared with the ${comparisonLabel(trend.period.preset)}`}
        action={<GranularityToggle value={trend.granularity} available={trend.available_granularities} />}
      />
      <CardBody>
        {hasData ? (
          <>
            <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="text-2xl font-semibold tracking-tight">{formatCurrency(total, { decimals: false })}</p>
                <div className="mt-1 flex items-center gap-1.5 text-xs">
                  <ChangeIndicator change={change} sentiment={sentimentFor(change, true)} />
                  <span className="text-muted-foreground">vs {formatCurrency(previous, { decimals: false })}</span>
                </div>
              </div>
              <ChartLegend
                items={[
                  { key: "current", color: CHART_COLORS.primary, label: "This period" },
                  { key: "previous", color: CHART_COLORS.comparison, label: "Previous period" },
                ]}
              />
            </div>
            <RevenueChart data={data} />
            {data.some((d) => d.partialDays !== null) ? (
              <p className="mt-2 text-[11px] text-subtle-foreground">
                * Partial {trend.granularity === "monthly" ? "month" : "week"} at the edge of the range — it covers
                fewer days, in both this and the previous period.
              </p>
            ) : null}
            <DataTableDisclosure>
              <MiniTable
                headers={["Period", "Revenue", "Previous", "Orders"]}
                rows={data.map((d) => [d.partialDays !== null ? `${d.range} (partial)` : d.range, formatCurrency(d.revenue), formatCurrency(d.previous), formatInteger(d.orders)])}
              />
            </DataTableDisclosure>
          </>
        ) : (
          <EmptyState title="No sales in this period" description="Revenue appears here once completed sales are recorded." />
        )}
      </CardBody>
    </Card>
  );
}

export function PanelSkeleton({ height = "h-72", title }: { height?: string; title?: string }) {
  return (
    <Card className="h-full">
      <div className="px-5 pt-4">
        {title ? <p className="text-sm font-semibold">{title}</p> : <Skeleton className="h-4 w-32" />}
        <Skeleton className="mt-2 h-3 w-48" />
      </div>
      <div className="px-5 pt-4 pb-5">
        <Skeleton className={`w-full ${height}`} />
      </div>
    </Card>
  );
}
