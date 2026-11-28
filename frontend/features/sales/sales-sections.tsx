import { CircleAlert, Clock, Truck } from "lucide-react";
import Link from "next/link";

import { ErrorState } from "@/components/feedback";
import { StatGrid, StatTile } from "@/components/stat-tile";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { sectionsApi } from "@/features/sections/api";
import { BreakdownCard } from "@/features/sections/components/breakdown-list";
import { formatCompactCurrency, formatCurrency, formatInteger, formatPercent, titleCase, toNumber } from "@/lib/format";
import { comparisonLabel } from "@/lib/period";
import { settle } from "@/lib/settle";
import type { PeriodPreset } from "@/types/api";

function change(current: string | number, previous: string | number): number | null {
  const prev = toNumber(previous);
  return prev ? ((toNumber(current) - prev) / Math.abs(prev)) * 100 : null;
}

export async function SalesSections({ businessId, period }: { businessId: string; period: PeriodPreset }) {
  const result = await settle(sectionsApi.sales(businessId, period));
  if (!result.ok) {
    return (
      <Card>
        <ErrorState title="Sales analysis could not be loaded" message={result.error.message} />
      </Card>
    );
  }
  const d = result.data;
  const t = d.totals;
  const against = `vs ${comparisonLabel(d.period.preset)}`;
  const revenueChange = change(t.revenue, t.previous_revenue);
  const ordersChange = change(t.orders, t.previous_orders);
  const aovChange = change(t.average_order_value, t.previous_average_order_value);
  const dv = d.deliveries;

  return (
    <>
      <StatGrid>
        <StatTile label="Revenue" value={formatCurrency(t.revenue, { decimals: false })} change={{ pct: revenueChange, sentiment: sentimentFor(revenueChange, true), against }} />
        <StatTile label="Orders" value={formatInteger(t.orders)} change={{ pct: ordersChange, sentiment: sentimentFor(ordersChange, true), against }} detail={`${formatInteger(t.cancelled_orders)} cancelled`} />
        <StatTile label="Average order value" value={formatCompactCurrency(t.average_order_value)} change={{ pct: aovChange, sentiment: sentimentFor(aovChange, true), against }} />
        <StatTile label="Units sold" value={formatInteger(t.units)} detail="Across all products" />
        <StatTile
          label="On-time deliveries"
          icon={<Truck className="size-3.5" aria-hidden="true" />}
          value={formatPercent(dv.on_time_rate_pct)}
          detail={`${formatInteger(dv.on_time)} of ${formatInteger(dv.on_time + dv.late + dv.delayed + dv.failed)} due`}
        />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <BreakdownCard title="By product category" description="Revenue · share · change" rows={d.by_category} />
        <BreakdownCard title="By customer type" description="Revenue · share · change" rows={d.by_customer_type} />
        <BreakdownCard title="By province" description="Customer location" rows={d.by_province} />
      </div>

      <div className="grid gap-6 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader title="Top customers" description="By revenue in the period" />
          <div className="mt-3">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Customer</TableHead>
                  <TableHead className="text-right">Orders</TableHead>
                  <TableHead className="text-right">Revenue</TableHead>
                  <TableHead className="text-right">Share</TableHead>
                  <TableHead className="text-right">Change</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {d.top_customers.map((c) => (
                  <TableRow key={c.customer_id} className="hover:bg-muted/40">
                    <TableCell>
                      <Link href={`/customers/${c.customer_id}`} className="font-medium hover:underline">
                        {c.name}
                      </Link>
                      <p className="text-xs text-muted-foreground">{titleCase(c.customer_type)}</p>
                    </TableCell>
                    <TableCell className="tabular text-right">{formatInteger(c.orders)}</TableCell>
                    <TableCell className="tabular text-right font-medium">{formatCompactCurrency(c.revenue)}</TableCell>
                    <TableCell className="tabular text-right text-muted-foreground">{formatPercent(c.share_pct)}</TableCell>
                    <TableCell className="text-right">
                      <ChangeIndicator change={c.change_pct} sentiment={sentimentFor(c.change_pct, true)} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader title="Delivery performance" description="Deliveries scheduled in the period" />
          <CardBody className="flex flex-col gap-4">
            <dl className="grid grid-cols-4 gap-3 text-center">
              {[
                ["On time", dv.on_time],
                ["Late", dv.late],
                ["Delayed now", dv.delayed],
                ["Failed", dv.failed],
              ].map(([label, value]) => (
                <div key={label} className="rounded-md border border-border px-2 py-2">
                  <dt className="text-[11px] text-muted-foreground">{label}</dt>
                  <dd className="tabular text-lg font-semibold">{formatInteger(Number(value))}</dd>
                </div>
              ))}
            </dl>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Clock className="size-3.5" aria-hidden="true" />
              Late deliveries arrive {dv.average_delay_days ?? "—"} days late on average · {formatInteger(dv.pending)} not yet due
            </p>
            <div>
              <h3 className="mb-1 text-xs font-medium text-muted-foreground">Routes with the most late deliveries</h3>
              <ul className="divide-y divide-border text-sm">
                {dv.by_city.map((c) => (
                  <li key={c.city} className="flex items-center justify-between gap-3 py-1.5">
                    <span>{c.city}</span>
                    <span className="flex items-center gap-3 text-xs text-muted-foreground">
                      <span className="tabular">
                        {formatInteger(c.late)}/{formatInteger(c.deliveries)} late
                      </span>
                      <span className={`tabular w-12 text-right font-medium ${(c.late_rate_pct ?? 0) >= 25 ? "text-negative" : "text-foreground"}`}>
                        {(c.late_rate_pct ?? 0) >= 25 ? <CircleAlert className="mr-0.5 inline size-3" aria-hidden="true" /> : null}
                        {formatPercent(c.late_rate_pct)}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </CardBody>
        </Card>
      </div>
    </>
  );
}
