"use client";

import { useState } from "react";

import { SegmentedControl } from "@/components/ui/segmented-control";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { StockStatusBadge } from "@/features/dashboard/components/status-badges";
import { formatCompactCurrency, formatInteger } from "@/lib/format";
import type { StockRow } from "@/types/api";

type Filter = "all" | "attention" | "out" | "slow";

export function StockTable({ rows }: { rows: StockRow[] }) {
  const [filter, setFilter] = useState<Filter>("all");
  const counts = {
    attention: rows.filter((r) => r.status !== "in_stock").length,
    out: rows.filter((r) => r.status === "out_of_stock").length,
    slow: rows.filter((r) => r.slow_moving).length,
  };
  const visible = rows.filter((r) =>
    filter === "all" ? true : filter === "attention" ? r.status !== "in_stock" : filter === "out" ? r.status === "out_of_stock" : r.slow_moving,
  );

  return (
    <div>
      <div className="px-5 pt-3">
        <SegmentedControl<Filter>
          ariaLabel="Filter products"
          value={filter}
          onChange={setFilter}
          options={[
            { value: "all", label: `All (${rows.length})` },
            { value: "attention", label: `Low or out (${counts.attention})` },
            { value: "out", label: `Out of stock (${counts.out})` },
            { value: "slow", label: `Slow-moving (${counts.slow})` },
          ]}
        />
      </div>
      <div className="mt-3">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Product</TableHead>
              <TableHead className="text-right">On hand</TableHead>
              <TableHead className="text-right">Reorder at</TableHead>
              <TableHead className="text-right">Sold / day</TableHead>
              <TableHead className="text-right">Days of cover</TableHead>
              <TableHead className="text-right">On order</TableHead>
              <TableHead className="text-right">Value</TableHead>
              <TableHead>Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visible.map((r) => (
              <TableRow key={r.product_id} className="hover:bg-muted/40">
                <TableCell className="max-w-64">
                  <p className="truncate font-medium" title={r.name}>{r.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {r.sku} · {r.category}
                    {r.slow_moving ? " · slow-moving" : ""}
                  </p>
                </TableCell>
                <TableCell className="tabular text-right">{formatInteger(r.quantity_on_hand)}</TableCell>
                <TableCell className="tabular text-right text-muted-foreground">{formatInteger(r.reorder_level)}</TableCell>
                <TableCell className="tabular text-right text-muted-foreground">{r.avg_daily_units_sold}</TableCell>
                <TableCell className="tabular text-right">{r.days_of_cover ?? "—"}</TableCell>
                <TableCell className="tabular text-right text-muted-foreground">{r.on_order_quantity ? formatInteger(r.on_order_quantity) : "—"}</TableCell>
                <TableCell className="tabular text-right font-medium">{formatCompactCurrency(r.value)}</TableCell>
                <TableCell>
                  <StockStatusBadge status={r.status} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
