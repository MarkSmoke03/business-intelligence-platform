import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";

import { EmptyState, ErrorState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { ReactNode } from "react";

import { dashboardApi, type DashboardParams, type TransactionFilterValues } from "@/features/dashboard/api";
import { TransactionStatusBadge } from "@/features/dashboard/components/status-badges";
import { formatCurrency, formatDateNumeric, formatInteger } from "@/lib/format";
import { settle } from "@/lib/settle";
import { cn } from "@/lib/utils";

type Props = {
  params: DashboardParams;
  page: number;
  query: Record<string, string>;
  basePath?: string;
  filters?: TransactionFilterValues;
  pageSize?: number;
  /** Rendered in the card header, e.g. search and status filters. */
  toolbar?: ReactNode;
};

function pageHref(basePath: string, query: Record<string, string>, page: number): string {
  const params = new URLSearchParams(query);
  if (page <= 1) params.delete("page");
  else params.set("page", String(page));
  const qs = params.toString();
  return qs ? `${basePath}?${qs}#transactions` : `${basePath}#transactions`;
}

export async function TransactionsPanel({ params, page, query, basePath = "/", filters, pageSize = 10, toolbar }: Props) {
  const result = await settle(dashboardApi.transactions(params, page, pageSize, filters));
  if (!result.ok) {
    return (
      <Card id="transactions">
        <CardHeader title="Recent transactions" />
        <ErrorState message={result.error.message} />
      </Card>
    );
  }
  const { items, meta } = result.data;
  const first = (meta.page - 1) * meta.page_size + 1;
  const last = Math.min(meta.page * meta.page_size, meta.total_items);

  return (
    <Card id="transactions" className="scroll-mt-20">
      <CardHeader
        title={toolbar ? "Transactions" : "Recent transactions"}
        description="Sales in the selected period, newest first · payment status as of today"
        action={toolbar}
      />
      {items.length === 0 ? (
        <EmptyState title={filters?.q || filters?.status ? "No transactions match these filters" : "No transactions in this period"} />
      ) : (
        <>
          <div className="mt-3">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Transaction</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead>Customer</TableHead>
                  <TableHead>Products</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((t) => (
                  <TableRow key={t.sale_id} className="hover:bg-muted/40">
                    <TableCell className="font-mono text-xs">{t.sale_number}</TableCell>
                    <TableCell className="tabular text-muted-foreground">{formatDateNumeric(t.sale_date)}</TableCell>
                    <TableCell className="max-w-56 truncate font-medium">{t.customer_name}</TableCell>
                    <TableCell className="max-w-72 truncate text-muted-foreground" title={t.product_summary}>
                      {t.product_summary}
                    </TableCell>
                    <TableCell className={cn("tabular text-right font-medium", t.status === "cancelled" && "text-subtle-foreground line-through")}>
                      {formatCurrency(t.amount)}
                    </TableCell>
                    <TableCell>
                      <TransactionStatusBadge status={t.status} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <nav aria-label="Transactions pagination" className="flex items-center justify-between gap-3 border-t border-border px-5 py-3">
            <p className="text-xs text-muted-foreground">
              Showing <span className="tabular font-medium text-foreground">{formatInteger(first)}–{formatInteger(last)}</span> of{" "}
              <span className="tabular font-medium text-foreground">{formatInteger(meta.total_items)}</span>
            </p>
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">
                Page {meta.page} of {meta.total_pages}
              </span>
              {meta.page > 1 ? (
                <Button asChild size="icon-sm" aria-label="Previous page">
                  <Link href={pageHref(basePath, query, meta.page - 1)} scroll={false}>
                    <ChevronLeft />
                  </Link>
                </Button>
              ) : (
                <Button size="icon-sm" disabled aria-label="Previous page">
                  <ChevronLeft />
                </Button>
              )}
              {meta.page < meta.total_pages ? (
                <Button asChild size="icon-sm" aria-label="Next page">
                  <Link href={pageHref(basePath, query, meta.page + 1)} scroll={false}>
                    <ChevronRight />
                  </Link>
                </Button>
              ) : (
                <Button size="icon-sm" disabled aria-label="Next page">
                  <ChevronRight />
                </Button>
              )}
            </div>
          </nav>
        </>
      )}
    </Card>
  );
}
