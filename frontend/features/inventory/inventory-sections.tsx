import { CircleAlert, CircleX, Package, Truck, TriangleAlert } from "lucide-react";

import { ErrorState } from "@/components/feedback";
import { StatGrid, StatTile } from "@/components/stat-tile";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { StockTable } from "@/features/inventory/stock-table";
import { sectionsApi } from "@/features/sections/api";
import { formatCompactCurrency, formatDateNumeric, formatInteger, formatPercent, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";
import type { PeriodPreset, PurchaseOrderRow } from "@/types/api";

function LateBadge({ days, open }: { days: number; open: boolean }) {
  if (days <= 0) return <Badge tone="neutral">{open ? "On schedule" : "On time"}</Badge>;
  return (
    <Badge tone={open ? "critical" : "warning"}>
      <CircleAlert aria-hidden="true" />
      {days} day{days === 1 ? "" : "s"} late
    </Badge>
  );
}

function PurchaseOrderTable({ rows, open }: { rows: PurchaseOrderRow[]; open: boolean }) {
  if (rows.length === 0) return <p className="px-5 py-6 text-sm text-muted-foreground">{open ? "No open purchase orders." : "No receipts yet."}</p>;
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Order</TableHead>
          <TableHead>{open ? "Expected" : "Received"}</TableHead>
          <TableHead className="text-right">Value</TableHead>
          <TableHead>{open ? "Delivery" : "Timeliness"}</TableHead>
          {open ? null : <TableHead>Paid</TableHead>}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((po) => (
          <TableRow key={po.purchase_order_id}>
            <TableCell>
              <p className="font-mono text-xs">{po.po_number}</p>
              <p className="max-w-48 truncate text-xs text-muted-foreground">{po.supplier_name}</p>
            </TableCell>
            <TableCell className="tabular text-muted-foreground">
              {formatDateNumeric(open ? po.expected_date : (po.received_date ?? po.expected_date))}
            </TableCell>
            <TableCell className="tabular text-right font-medium">{formatCompactCurrency(po.total_amount)}</TableCell>
            <TableCell>
              <LateBadge days={po.days_late} open={open} />
            </TableCell>
            {open ? null : (
              <TableCell className="text-xs text-muted-foreground">{po.paid_date ? formatDateNumeric(po.paid_date) : "Unpaid"}</TableCell>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export async function InventorySections({ businessId, period }: { businessId: string; period: PeriodPreset }) {
  const result = await settle(sectionsApi.inventory(businessId, period));
  if (!result.ok) {
    return (
      <Card>
        <ErrorState title="Inventory could not be loaded" message={result.error.message} />
      </Card>
    );
  }
  const inv = result.data;
  const low = inv.stock.filter((r) => r.status === "low_stock").length;
  const out = inv.stock.filter((r) => r.status === "out_of_stock").length;
  const lateOpen = inv.open_purchase_orders.filter((p) => p.days_late > 0);
  const openValue = inv.open_purchase_orders.reduce((sum, p) => sum + toNumber(p.total_amount), 0);

  return (
    <>
      <StatGrid>
        <StatTile label="Inventory value" icon={<Package className="size-3.5" aria-hidden="true" />} value={formatCompactCurrency(inv.total_value)} detail={`${formatInteger(inv.stock.length)} SKUs at cost`} />
        <StatTile label="Low stock" icon={<TriangleAlert className="size-3.5 text-status-warning" aria-hidden="true" />} value={formatInteger(low)} detail="At or below reorder level" />
        <StatTile label="Out of stock" icon={<CircleX className="size-3.5 text-status-critical" aria-hidden="true" />} value={formatInteger(out)} detail="Sales are being lost" />
        <StatTile label="Open purchase orders" icon={<Truck className="size-3.5" aria-hidden="true" />} value={formatInteger(inv.open_purchase_orders.length)} detail={`${formatCompactCurrency(openValue)} on order`} />
        <StatTile
          label="Late supplier orders"
          value={formatInteger(lateOpen.length)}
          valueClassName={lateOpen.length ? "text-negative" : undefined}
          detail={lateOpen.length ? `Oldest ${Math.max(...lateOpen.map((p) => p.days_late))} days past expected` : "All open orders on schedule"}
        />
      </StatGrid>

      <Card>
        <CardHeader title="Stock by product" description={`Current position as of ${formatDateNumeric(inv.as_of)} · sales rate over the last 30 days`} />
        <StockTable rows={inv.stock} />
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader title="Open purchase orders" description="Ordered, not yet received" />
          <div className="mt-3"><PurchaseOrderTable rows={inv.open_purchase_orders} open /></div>
        </Card>
        <Card>
          <CardHeader title="Recent receipts" description="Latest deliveries from suppliers" />
          <div className="mt-3"><PurchaseOrderTable rows={inv.recent_receipts} open={false} /></div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Supplier performance" description="Orders received in the selected period" />
        <div className="mt-3">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Supplier</TableHead>
                <TableHead className="text-right">Lead time</TableHead>
                <TableHead className="text-right">Received</TableHead>
                <TableHead className="text-right">On time</TableHead>
                <TableHead className="text-right">Avg delay</TableHead>
                <TableHead className="text-right">Spend</TableHead>
                <TableHead className="text-right">Open orders</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {inv.suppliers.map((s) => (
                <TableRow key={s.supplier_id}>
                  <TableCell>
                    <p className="font-medium">{s.name}</p>
                    <p className="text-xs text-muted-foreground">{s.city}</p>
                  </TableCell>
                  <TableCell className="tabular text-right text-muted-foreground">{s.lead_time_days} days</TableCell>
                  <TableCell className="tabular text-right">{formatInteger(s.orders_received)}</TableCell>
                  <TableCell className={`tabular text-right font-medium ${(s.on_time_rate_pct ?? 100) < 70 ? "text-negative" : ""}`}>{formatPercent(s.on_time_rate_pct)}</TableCell>
                  <TableCell className="tabular text-right text-muted-foreground">{s.average_delay_days !== null ? `${s.average_delay_days} days` : "—"}</TableCell>
                  <TableCell className="tabular text-right">{formatCompactCurrency(s.spend)}</TableCell>
                  <TableCell className="tabular text-right text-muted-foreground">
                    {s.open_orders ? `${s.open_orders} · ${formatCompactCurrency(s.open_value)}` : "—"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Card>
    </>
  );
}
