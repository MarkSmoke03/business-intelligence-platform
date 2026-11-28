import { CircleAlert, Clock, Users } from "lucide-react";
import type { Metadata } from "next";

import { ErrorState } from "@/components/feedback";
import { StatGrid, StatTile } from "@/components/stat-tile";
import { Card, CardHeader } from "@/components/ui/card";
import { CustomerTable } from "@/features/customers/customer-table";
import { sectionsApi } from "@/features/sections/api";
import { formatCompactCurrency, formatInteger, toNumber } from "@/lib/format";
import { comparisonLabel, parsePeriod, PERIOD_PRESETS } from "@/lib/period";
import { settle } from "@/lib/settle";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Customers" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function CustomersPage({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  const { business } = await getWorkspace();
  const period = parsePeriod(raw.period, "90d");
  const result = await settle(sectionsApi.customers(business.id, period));
  if (!result.ok) {
    return (
      <Card className="mx-auto max-w-xl">
        <ErrorState title="Customers could not be loaded" message={result.error.message} />
      </Card>
    );
  }
  const rows = result.data.customers;
  const active = rows.filter((r) => r.orders > 0).length;
  const outstanding = rows.reduce((s, r) => s + toNumber(r.outstanding), 0);
  const overdue = rows.reduce((s, r) => s + toNumber(r.overdue), 0);
  const overLimit = rows.filter((r) => (r.credit_used_pct ?? 0) > 100);
  const payers = rows.filter((r) => r.average_days_to_pay !== null);
  const avgDays = payers.length ? payers.reduce((s, r) => s + (r.average_days_to_pay ?? 0), 0) / payers.length : null;
  const label = PERIOD_PRESETS.find((p) => p.value === period)?.label.toLowerCase();

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <StatGrid>
        <StatTile label="Customers" icon={<Users className="size-3.5" aria-hidden="true" />} value={formatInteger(rows.length)} detail={`${formatInteger(active)} ordered in the ${label}`} />
        <StatTile label="Outstanding" value={formatCompactCurrency(outstanding)} detail="Unpaid invoices, today" />
        <StatTile label="Overdue" icon={<CircleAlert className="size-3.5 text-status-critical" aria-hidden="true" />} value={formatCompactCurrency(overdue)} valueClassName="text-negative" detail={`${formatInteger(rows.filter((r) => toNumber(r.overdue) > 0).length)} customers past due`} />
        <StatTile label="Over credit limit" value={formatInteger(overLimit.length)} valueClassName={overLimit.length ? "text-negative" : undefined} detail={overLimit.length ? overLimit.slice(0, 2).map((r) => r.name).join(", ") : "All within limits"} />
        <StatTile label="Average days to pay" icon={<Clock className="size-3.5" aria-hidden="true" />} value={avgDays !== null ? avgDays.toFixed(0) : "—"} detail="Across customers, last 12 months" />
      </StatGrid>
      <Card>
        <CardHeader title="All customers" description={`Revenue for the ${label} (change vs ${comparisonLabel(period)}) · balances as of today`} />
        <CustomerTable rows={rows} />
      </Card>
    </div>
  );
}
