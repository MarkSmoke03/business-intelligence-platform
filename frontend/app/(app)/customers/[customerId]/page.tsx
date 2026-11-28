import { ArrowLeft, CircleAlert, Clock, Mail, MapPin, Phone } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { CHART_COLORS } from "@/components/charts/chart-tooltip";
import { ColumnChart } from "@/components/charts/column-chart";
import { DataTableDisclosure, MiniTable } from "@/components/charts/data-table-disclosure";
import { ErrorState } from "@/components/feedback";
import { StatGrid, StatTile } from "@/components/stat-tile";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { TransactionStatusBadge } from "@/features/dashboard/components/status-badges";
import { sectionsApi } from "@/features/sections/api";
import { formatCompactCurrency, formatCurrency, formatDate, formatDateNumeric, formatInteger, formatPercent, titleCase, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Customer" };

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export default async function CustomerPage({ params }: { params: Promise<{ customerId: string }> }) {
  const { customerId } = await params;
  const { business } = await getWorkspace();
  const result = await settle(sectionsApi.customer(business.id, customerId));
  if (!result.ok) {
    if (result.error.status === 404 || result.error.status === 422) notFound();
    return (
      <Card className="mx-auto max-w-xl">
        <ErrorState title="This customer could not be loaded" message={result.error.message} />
      </Card>
    );
  }
  const c = result.data;
  const overLimit = (c.credit_used_pct ?? 0) > 100;
  const slow = c.average_days_to_pay !== null && c.average_days_to_pay > c.payment_terms_days + 7;
  const chart = c.monthly_revenue.map((m) => {
    const [y, mo] = m.month.split("-").map(Number);
    const label = `${MONTHS[(mo ?? 1) - 1]} ${String(y).slice(2)}`;
    return { label, title: label, revenue: toNumber(m.revenue) };
  });

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <div>
        <Link href="/customers" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
          <ArrowLeft className="size-3.5" aria-hidden="true" /> All customers
        </Link>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <h2 className="text-xl font-semibold tracking-tight">{c.name}</h2>
          <Badge>{c.code}</Badge>
          <Badge tone="info">{titleCase(c.customer_type)}</Badge>
          {c.imported ? <Badge tone="info">Imported</Badge> : null}
          {overLimit ? (
            <Badge tone="critical">
              <CircleAlert aria-hidden="true" />
              Over credit limit
            </Badge>
          ) : null}
        </div>
        <p className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
          <span className="flex items-center gap-1"><MapPin className="size-3.5" aria-hidden="true" />{c.city}{c.province ? `, ${c.province}` : ""}</span>
          {c.phone ? <span className="flex items-center gap-1"><Phone className="size-3.5" aria-hidden="true" />{c.phone}</span> : null}
          {c.email ? <span className="flex items-center gap-1"><Mail className="size-3.5" aria-hidden="true" />{c.email}</span> : null}
          <span>Terms: {c.payment_terms_days ? `${c.payment_terms_days} days` : "cash"}</span>
          {c.customer_since ? <span>Customer since {formatDate(c.customer_since)}</span> : null}
        </p>
      </div>

      <StatGrid>
        <StatTile label="Revenue, last 12 months" value={formatCompactCurrency(c.revenue_12m)} detail={`${formatInteger(c.orders_12m)} orders`} />
        <StatTile label="Lifetime revenue" value={formatCompactCurrency(c.lifetime_revenue)} detail={c.first_order_date ? `Since ${formatDate(c.first_order_date)}` : "No orders yet"} />
        <StatTile label="Outstanding" value={formatCompactCurrency(c.outstanding)} detail={`${formatPercent(c.credit_used_pct)} of ${formatCompactCurrency(c.credit_limit)} limit`} valueClassName={overLimit ? "text-negative" : undefined} />
        <StatTile label="Overdue" value={formatCompactCurrency(c.overdue)} valueClassName={toNumber(c.overdue) > 0 ? "text-negative" : undefined} detail={`${formatInteger(c.open_invoices.filter((i) => i.days_overdue > 0).length)} invoices past due`} />
        <StatTile
          label="Average days to pay"
          icon={<Clock className="size-3.5" aria-hidden="true" />}
          value={c.average_days_to_pay ?? "—"}
          valueClassName={slow ? "text-negative" : undefined}
          detail={slow ? `Slower than ${c.payment_terms_days}-day terms` : "Within terms"}
        />
      </StatGrid>

      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Monthly revenue" description="Last 12 months" />
          <CardBody>
            <ColumnChart data={chart} series={[{ key: "revenue", label: "Revenue", color: CHART_COLORS.primary }]} height="h-56" />
            <DataTableDisclosure>
              <MiniTable headers={["Month", "Revenue", "Orders"]} rows={c.monthly_revenue.map((m, i) => [chart[i]?.label ?? m.month, formatCurrency(m.revenue), formatInteger(m.orders)])} />
            </DataTableDisclosure>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Top products" description="Last 12 months" />
          <CardBody>
            {c.top_products.length === 0 ? (
              <p className="text-sm text-muted-foreground">No purchases in the last 12 months.</p>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {c.top_products.map((p) => (
                  <li key={p.product_id} className="flex items-center justify-between gap-3 py-2">
                    <span className="min-w-0 truncate">{p.name}</span>
                    <span className="text-right">
                      <span className="tabular block font-medium">{formatCompactCurrency(p.revenue)}</span>
                      <span className="tabular text-xs text-muted-foreground">{formatInteger(p.units)} units</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Open invoices" description={`${formatInteger(c.open_invoices.length)} unpaid, oldest first`} />
        {c.open_invoices.length === 0 ? (
          <p className="px-5 py-6 text-sm text-muted-foreground">Nothing outstanding.</p>
        ) : (
          <div className="mt-3 max-h-96 overflow-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Invoice</TableHead>
                  <TableHead>Issued</TableHead>
                  <TableHead>Due</TableHead>
                  <TableHead className="text-right">Total</TableHead>
                  <TableHead className="text-right">Paid</TableHead>
                  <TableHead className="text-right">Outstanding</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {c.open_invoices.map((i) => (
                  <TableRow key={i.invoice_id}>
                    <TableCell className="font-mono text-xs">{i.invoice_number}</TableCell>
                    <TableCell className="tabular text-muted-foreground">{formatDateNumeric(i.issue_date)}</TableCell>
                    <TableCell className="tabular text-muted-foreground">{formatDateNumeric(i.due_date)}</TableCell>
                    <TableCell className="tabular text-right">{formatCurrency(i.total_amount)}</TableCell>
                    <TableCell className="tabular text-right text-muted-foreground">{formatCurrency(i.amount_paid)}</TableCell>
                    <TableCell className="tabular text-right font-medium">{formatCurrency(i.outstanding)}</TableCell>
                    <TableCell>
                      {i.days_overdue > 0 ? (
                        <Badge tone={i.days_overdue > 60 ? "critical" : "warning"}>
                          <CircleAlert aria-hidden="true" />
                          {i.days_overdue} days overdue
                        </Badge>
                      ) : (
                        <Badge>Not yet due</Badge>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </Card>

      <Card>
        <CardHeader title="Recent orders" />
        <div className="mt-3">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Order</TableHead>
                <TableHead>Date</TableHead>
                <TableHead className="text-right">Items</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                <TableHead>Payment</TableHead>
                <TableHead>Delivery</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {c.recent_orders.map((o) => (
                <TableRow key={o.sale_id}>
                  <TableCell className="font-mono text-xs">{o.sale_number}</TableCell>
                  <TableCell className="tabular text-muted-foreground">{formatDateNumeric(o.sale_date)}</TableCell>
                  <TableCell className="tabular text-right text-muted-foreground">{formatInteger(o.item_count)}</TableCell>
                  <TableCell className="tabular text-right font-medium">{formatCurrency(o.amount)}</TableCell>
                  <TableCell><TransactionStatusBadge status={o.status} /></TableCell>
                  <TableCell className="text-xs text-muted-foreground">{o.delivery_status ? titleCase(o.delivery_status) : "Collected"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Card>
    </div>
  );
}
