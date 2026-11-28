import { EmptyState, ErrorState } from "@/components/feedback";
import { Card, CardHeader } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { dashboardApi, type DashboardParams } from "@/features/dashboard/api";
import { BarMeter } from "@/features/dashboard/components/bar-meter";
import { ChangeIndicator, sentimentFor } from "@/features/dashboard/components/change-indicator";
import { StockStatusBadge } from "@/features/dashboard/components/status-badges";
import { formatCompactCurrency, formatCurrency, formatInteger, formatPercent, toNumber } from "@/lib/format";
import { settle } from "@/lib/settle";

export async function TopProductsPanel({
  params,
  limit = 8,
  title = "Top products",
}: {
  params: DashboardParams;
  limit?: number;
  title?: string;
}) {
  const result = await settle(dashboardApi.topProducts(params, limit));
  if (!result.ok) {
    return (
      <Card className="h-full">
        <CardHeader title={title} />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const { products, total_revenue } = result.data;
  const max = Math.max(0, ...products.map((p) => toNumber(p.revenue)));

  return (
    <Card className="h-full">
      <CardHeader
        title={title}
        description={`By revenue · ${formatCompactCurrency(total_revenue)} total across all products`}
      />
      {products.length === 0 ? (
        <EmptyState title="No product sales in this period" />
      ) : (
        <div className="mt-3">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Product</TableHead>
                <TableHead className="text-right">Units</TableHead>
                <TableHead className="w-[24%] min-w-32">Revenue</TableHead>
                <TableHead className="text-right">Share</TableHead>
                <TableHead className="text-right">Change</TableHead>
                <TableHead className="hidden text-right 2xl:table-cell">Margin</TableHead>
                <TableHead>Stock</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {products.map((p) => (
                <TableRow key={p.product_id} className="hover:bg-muted/40">
                  <TableCell className="max-w-56">
                    <p className="truncate font-medium" title={p.name}>
                      {p.name}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {p.sku} · {p.category}
                    </p>
                  </TableCell>
                  <TableCell className="tabular text-right">
                    <span title={`${formatInteger(p.units_sold)} × ${p.unit_of_measure}`}>{formatInteger(p.units_sold)}</span>
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-3">
                      <div className="flex-1">
                        <BarMeter value={toNumber(p.revenue)} max={max} label={`Revenue ${formatCurrency(p.revenue)}`} />
                      </div>
                      <span className="tabular w-14 text-right text-xs font-medium">{formatCompactCurrency(p.revenue)}</span>
                    </div>
                  </TableCell>
                  <TableCell className="tabular text-right text-muted-foreground">{formatPercent(p.share_pct)}</TableCell>
                  <TableCell className="text-right">
                    <ChangeIndicator change={p.change_pct} sentiment={sentimentFor(p.change_pct, true)} />
                  </TableCell>
                  <TableCell className="tabular hidden text-right text-muted-foreground 2xl:table-cell">
                    {formatPercent(p.gross_margin_pct)}
                  </TableCell>
                  <TableCell>
                    <StockStatusBadge status={p.stock_status} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </Card>
  );
}
